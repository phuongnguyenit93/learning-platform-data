# Hợp đồng EmbeddingModel và quan hệ với Model API

Trong Spring AI, EmbeddingModel là hợp đồng ứng dụng dùng để chuyển văn bản thành vector embedding. Hợp đồng này giúp mã nghiệp vụ gọi một mô hình embedding thông qua API thống nhất, trong khi phần tích hợp cụ thể chịu trách nhiệm giao tiếp với dịch vụ hoặc runtime của nhà cung cấp. EmbeddingModel cũng tham gia vào Model API tổng quát của Spring AI: nó nhận một request, gọi mô hình và trả về response có cấu trúc.

Hiểu rõ hợp đồng này giúp thiết kế ranh giới giữa ứng dụng, Spring AI và API của nhà cung cấp. Ứng dụng có thể dùng các phương thức tiện ích để lấy vector nhanh, hoặc làm việc ở mức request/response khi cần options, metadata và thông tin sử dụng. Khi kết hợp với VectorStore, cùng cấu hình embedding phải được áp dụng nhất quán cho cả tài liệu và truy vấn.

Sau bài học, bạn có thể:

- Mô tả vai trò của EmbeddingModel trong kiến trúc Spring AI.
- Giải thích quan hệ giữa EmbeddingModel, generic Model<I, O>, EmbeddingRequest và EmbeddingResponse.
- Phân biệt hợp đồng của Spring AI với API HTTP hoặc SDK riêng của nhà cung cấp.
- Chọn phương thức embedding đơn, embedding theo batch hoặc request/response tùy nhu cầu.
- Thiết kế lớp dịch vụ, xử lý lỗi và kiểm thử mà không để mã nghiệp vụ phụ thuộc trực tiếp vào một nhà cung cấp.

## 1. EmbeddingModel đứng ở đâu trong kiến trúc?

Một ứng dụng tìm kiếm ngữ nghĩa thường có các thành phần sau:

- **Ứng dụng nghiệp vụ:** nhận tài liệu, câu hỏi và quyết định cách xử lý.
- **EmbeddingModel:** chuyển văn bản thành vector theo hợp đồng của Spring AI.
- **Nhà cung cấp hoặc runtime embedding:** thực hiện phép tính bằng mô hình đã chọn, có thể ở dịch vụ đám mây hoặc hạ tầng tự quản lý.
- **VectorStore:** lưu vector cùng nội dung và metadata, sau đó tìm các vector gần với truy vấn.

Luồng tạo vector có thể hình dung như sau:

~~~mermaid
flowchart LR
    A[Ứng dụng Spring] --> B[EmbeddingModel]
    B --> C[Provider-specific adapter]
    C --> D[Model API hoặc model runtime]
    D --> C
    C --> B
    B --> E[Embedding vector]
    E --> F[VectorStore hoặc ứng dụng]
~~~

EmbeddingModel định nghĩa cách phần còn lại của ứng dụng yêu cầu embedding. Adapter của nhà cung cấp chuyển yêu cầu đó thành request mà dịch vụ hoặc runtime cụ thể hiểu được, sau đó chuyển response về kiểu dữ liệu Spring AI. Nhờ ranh giới này, mã nghiệp vụ không cần tự xây dựng URL, header xác thực, JSON payload hay cách đọc response riêng cho từng nhà cung cấp.

Ví dụ, ứng dụng có thể sử dụng một EmbeddingModel được cấu hình cho dịch vụ embedding từ xa hoặc một implementation kết nối tới mô hình chạy cục bộ. Phần nghiệp vụ vẫn gọi cùng loại hợp đồng, còn cách kết nối và cấu hình được quyết định ở tầng tích hợp.

## 2. Model API tổng quát của Spring AI

Spring AI định nghĩa một abstraction chung cho thao tác với mô hình. Có thể hiểu hợp đồng tổng quát theo dạng:

~~~java
public interface Model<I, O> {
    O call(I request);
}
~~~

Đây là cách viết rút gọn để minh họa ý tưởng: một model nhận kiểu request I và trả về kiểu response O. Trong API thực tế, các kiểu request/response tuân theo những interface và cấu trúc của Spring AI.

Các loại model khác nhau chuyên biệt hóa hợp đồng này:

| Hợp đồng | Đầu vào | Đầu ra | Mục đích |
|---|---|---|---|
| ChatModel | Chat request | Chat response | Sinh hoặc trao đổi nội dung hội thoại |
| EmbeddingModel | Embedding request | Embedding response | Chuyển văn bản thành vector |
| ImageModel | Image generation request | Image response | Tạo hình ảnh theo khả năng implementation |

EmbeddingModel chuyên biệt hóa Model API cho bài toán embedding. Về mặt khái niệm, nó có quan hệ:

~~~java
public interface EmbeddingModel
        extends Model<EmbeddingRequest, EmbeddingResponse> {
    // Các phương thức tiện ích dành cho embedding.
}
~~~

Điều này có hai lợi ích. Thứ nhất, embedding tuân theo cùng mẫu request/response mà Spring AI dùng cho các loại model khác. Thứ hai, EmbeddingModel có thể cung cấp các phương thức thuận tiện cho tác vụ thường gặp, chẳng hạn đưa một chuỗi hoặc danh sách chuỗi vào và nhận vector đầu ra.

Không nên hiểu Model API là một endpoint HTTP duy nhất. Đây là abstraction ở tầng Java của Spring AI. API HTTP, giao thức RPC hoặc SDK của nhà cung cấp nằm ở tầng bên dưới và được implementation cụ thể sử dụng.

## 3. Hợp đồng EmbeddingModel

Hợp đồng EmbeddingModel tập trung vào một việc: nhận nội dung văn bản và trả về biểu diễn vector của nội dung đó. Một số phương thức tiện ích thường dùng gồm:

~~~java
float[] vector = embeddingModel.embed("Nội dung cần mã hóa");

List<float[]> vectors = embeddingModel.embed(
    List.of("Đoạn thứ nhất", "Đoạn thứ hai")
);
~~~

Phương thức nhận một chuỗi phù hợp khi ứng dụng cần embedding cho một câu hỏi hoặc một đoạn văn. Phương thức nhận danh sách phù hợp khi xử lý nhiều đoạn trong ingestion hoặc khi muốn giảm overhead bằng cách gửi batch, tùy khả năng implementation và giới hạn của nhà cung cấp.

Ở mức hợp đồng tổng quát, EmbeddingModel còn có thao tác call(EmbeddingRequest) trả về EmbeddingResponse. Cách này hữu ích khi tầng ứng dụng cần làm việc với request options hoặc giữ thông tin response thay vì chỉ lấy mảng vector.

### 3.1. Đầu vào: EmbeddingRequest và options

EmbeddingRequest biểu diễn dữ liệu đầu vào và các tùy chọn của một lần gọi embedding. Nó có thể mang một hoặc nhiều chuỗi cần mã hóa cùng EmbeddingOptions phù hợp với implementation.

Những tùy chọn thường gặp tùy nhà cung cấp:

- Tên model hoặc model deployment.
- Số chiều đầu ra nếu model hỗ trợ chọn chiều.
- Định dạng mã hóa hoặc kiểu dữ liệu đầu ra.
- Các tham số đặc thù của provider.
- Giới hạn batch hoặc cấu hình riêng cho tác vụ.

Không phải mọi provider đều hỗ trợ cùng một tập options. Một tùy chọn chỉ có ý nghĩa khi implementation tương ứng hỗ trợ và chuyển nó tới model API. Nếu ứng dụng truyền một option không được hỗ trợ, hành vi có thể là bị từ chối, bị bỏ qua hoặc phát sinh lỗi tùy adapter; cần kiểm tra tài liệu của implementation đang dùng.

### 3.2. Đầu ra: EmbeddingResponse

EmbeddingResponse là response có cấu trúc của Spring AI. Nó chứa các kết quả embedding và metadata liên quan đến lần gọi. Mỗi kết quả embedding biểu diễn vector của một đầu vào; response có thể giữ thêm thông tin như chỉ mục kết quả hoặc dữ liệu usage do provider trả về.

Khi chỉ gọi phương thức tiện ích embed(...), ứng dụng thường nhận trực tiếp các mảng float[]. Cách này đơn giản cho tính toán hoặc xử lý tiếp. Khi cần metadata, usage hoặc thông tin response, làm việc ở mức request/response phù hợp hơn.

Không phải dịch vụ nào cũng trả về đầy đủ thông tin usage hay metadata. Adapter có thể chỉ ánh xạ những trường mà provider cung cấp và implementation hỗ trợ. Ứng dụng nên coi các trường tùy chọn là dữ liệu có thể vắng mặt.

### 3.3. Những bất biến cần kiểm tra

Một lần gọi embedding thành công về mặt giao thức chưa đủ để bảo đảm dữ liệu phù hợp với pipeline. Ứng dụng nên kiểm tra:

- Số lượng vector trả về tương ứng với số đầu vào theo hợp đồng batch.
- Mỗi vector có số chiều đúng với embedding profile đang dùng.
- Các thành phần là số hữu hạn, không có NaN hoặc vô cực.
- Thứ tự kết quả được ghép với đúng đầu vào theo hợp đồng của implementation.
- Vector tài liệu và vector truy vấn thuộc không gian tương thích.
- Cách chuẩn hóa và metric phù hợp với cấu hình VectorStore.

Nếu số chiều thay đổi, schema của kho vector và index cũng phải được xem xét. Không nên âm thầm chèn vector có số chiều khác vào cùng một collection.

## 4. EmbeddingModel và Model API của nhà cung cấp

Có hai lớp thường bị gọi chung là “Model API”:

1. **Model API của Spring AI:** abstraction Java chuẩn hóa cách ứng dụng gọi model thông qua request và response.
2. **Model API của nhà cung cấp:** giao diện cụ thể mà dịch vụ hoặc runtime cung cấp, thường là HTTP endpoint hoặc SDK.

Ví dụ, một dịch vụ từ xa có thể yêu cầu request JSON chứa danh sách input, tên model và các options; response có thể chứa danh sách vector, index và usage. Implementation EmbeddingModel tương ứng chịu trách nhiệm chuyển đổi giữa kiểu request/response của Spring AI và schema riêng của dịch vụ.

| Trách nhiệm | Spring AI EmbeddingModel | Provider Model API |
|---|---|---|
| Kiểu dữ liệu | EmbeddingRequest, EmbeddingResponse, vector | JSON, protobuf hoặc kiểu SDK riêng |
| Cách gọi | Phương thức Java của hợp đồng | HTTP, RPC hoặc SDK |
| Xác thực | Được cấu hình qua implementation/client | API key, token, workload identity hoặc cơ chế riêng |
| Tùy chọn | Options mà implementation hỗ trợ | Tham số thực tế của endpoint |
| Lỗi | Được adapter chuyển thành lỗi trong tầng Java | HTTP status, lỗi giao thức hoặc lỗi SDK |
| Kết quả | Vector và response theo kiểu Spring AI | Schema response của nhà cung cấp |

Adapter không làm cho mọi provider có cùng năng lực. Nó chỉ chuẩn hóa phần hợp đồng chung và cung cấp cách truy cập những khả năng riêng mà implementation hỗ trợ. Khi cần một tính năng đặc thù, có thể phải cấu hình options chuyên biệt hoặc dùng API cấp thấp của provider ở một ranh giới được kiểm soát.

### Khi nào nên dùng abstraction và khi nào cần API riêng?

Dùng EmbeddingModel khi ứng dụng cần tạo vector và muốn giữ mã nghiệp vụ độc lập với provider. Đây là lựa chọn phù hợp cho phần lớn luồng ingestion và truy vấn của VectorStore.

Chỉ dùng API riêng của provider khi có yêu cầu cụ thể mà abstraction hiện tại chưa thể hiện, ví dụ một tham số đặc thù, một loại response bổ sung hoặc một thao tác quản trị model. Nên đặt phần tích hợp riêng đó sau một interface nội bộ để phần còn lại của ứng dụng không lan truyền kiểu dữ liệu và lỗi của nhà cung cấp.

## 5. Sử dụng EmbeddingModel trong ứng dụng Spring

Một service có thể nhận EmbeddingModel qua dependency injection và cung cấp API nội bộ đơn giản cho các lớp nghiệp vụ:

~~~java
import java.util.List;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Service;

@Service
public class TextEmbeddingService {

    private final EmbeddingModel embeddingModel;

    public TextEmbeddingService(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public float[] embedOne(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Text must not be blank");
        }
        return embeddingModel.embed(text);
    }

    public List<float[]> embedBatch(List<String> texts) {
        if (texts == null || texts.isEmpty()) {
            throw new IllegalArgumentException("Texts must not be empty");
        }
        if (texts.stream().anyMatch(text -> text == null || text.isBlank())) {
            throw new IllegalArgumentException("Texts must not contain blank values");
        }
        return embeddingModel.embed(texts);
    }
}
~~~

Service này giữ trách nhiệm kiểm tra đầu vào ở mức nghiệp vụ và ủy quyền việc tạo vector cho EmbeddingModel. Cấu hình provider, thông tin xác thực và model cụ thể nên được đặt ở tầng cấu hình ứng dụng theo hướng dẫn của starter/implementation đang sử dụng.

Ví dụ trên minh họa cách gọi hợp đồng, không quy định tên model hoặc số chiều. Các giá trị đó phụ thuộc implementation và phải khớp với embedding profile cùng schema VectorStore.

### Dùng request/response khi cần thông tin chi tiết

Khi cần truyền options hoặc giữ metadata response, tầng tích hợp có thể gọi phương thức call với một EmbeddingRequest đã được tạo từ input và options thích hợp:

~~~java
EmbeddingResponse response = embeddingModel.call(embeddingRequest);
~~~

embeddingRequest trong ví dụ là request đã được khởi tạo theo API và options của phiên bản Spring AI đang dùng. Cách tạo request cụ thể phụ thuộc constructor/builder được cung cấp trong phiên bản đó và loại EmbeddingOptions tương ứng. Sau khi nhận response, ứng dụng có thể đọc danh sách embedding và metadata mà implementation trả về.

Không nên chuyển toàn bộ response thành một kiểu dữ liệu nội bộ rồi vứt bỏ thông tin usage nếu hệ thống cần theo dõi chi phí. Ngược lại, nếu chỉ cần vector để lưu vào kho, phương thức embed(...) thường dễ đọc và đủ dùng.

## 6. Batch, kích thước input và hiệu năng

Batch embedding giúp gửi nhiều đoạn văn bản trong một lần gọi. Nó có thể giảm số request mạng và overhead, nhưng kích thước batch phải tuân theo giới hạn của model API. Giới hạn có thể tính theo số input, số token tổng, kích thước payload hoặc kết hợp các yếu tố đó.

Khi xử lý tài liệu lớn:

1. Chia tài liệu thành chunk trước khi embedding.
2. Gom các chunk thành batch trong giới hạn provider.
3. Gọi EmbeddingModel để tạo vector cho từng batch.
4. Kiểm tra số vector và số chiều đầu ra.
5. Ghép vector với đúng chunk, ID và metadata.
6. Ghi vào VectorStore theo lô nếu backend hỗ trợ.

Không nên tạo một batch không giới hạn chỉ vì phương thức nhận List<String>. Nếu batch quá lớn, provider có thể trả lỗi giới hạn, request timeout hoặc tiêu thụ bộ nhớ cao. Nếu batch quá nhỏ, overhead mạng tăng và throughput giảm.

### Ví dụ xử lý batch theo nhóm

~~~java
import java.util.ArrayList;
import java.util.List;

public class EmbeddingBatcher {

    public static <T> List<List<T>> partition(List<T> items, int batchSize) {
        if (items == null) {
            throw new IllegalArgumentException("Items must not be null");
        }
        if (batchSize <= 0) {
            throw new IllegalArgumentException("Batch size must be positive");
        }

        List<List<T>> batches = new ArrayList<>();
        for (int start = 0; start < items.size(); start += batchSize) {
            int end = Math.min(start + batchSize, items.size());
            batches.add(items.subList(start, end));
        }
        return batches;
    }
}
~~~

batchSize trong ví dụ là giới hạn ứng dụng tự chọn. Giá trị thực tế phải dựa trên giới hạn của provider, độ dài token trung bình, latency và bộ nhớ. Trong pipeline production, nên có cơ chế retry có giới hạn và xử lý riêng các input thất bại thay vì lặp vô hạn toàn bộ batch.

## 7. Lỗi, timeout và giới hạn của Model API

Gọi embedding là một thao tác phụ thuộc tài nguyên bên ngoài nếu model chạy từ xa. Các tình huống có thể gặp:

- Thông tin xác thực sai hoặc quyền truy cập không đủ.
- Model/deployment không tồn tại hoặc chưa sẵn sàng.
- Input rỗng, quá dài hoặc vượt giới hạn token.
- Batch vượt giới hạn request.
- Rate limit hoặc quota đã hết.
- Mạng lỗi, DNS lỗi hoặc timeout.
- Provider trả response thiếu dữ liệu hoặc sai định dạng.
- Số chiều thực tế không khớp với cấu hình của kho vector.

Ứng dụng nên phân loại lỗi theo khả năng khắc phục. Lỗi xác thực, cấu hình model và input không hợp lệ thường cần sửa cấu hình hoặc dữ liệu; retry ngay thường không giải quyết được. Rate limit và lỗi tạm thời có thể retry với exponential backoff, jitter và giới hạn số lần thử. Timeout cần được cấu hình phù hợp với kích thước batch và SLA.

Không retry vô hạn. Một request embedding có thể tiêu thụ quota hoặc chi phí mỗi lần thực hiện. Nếu batch chỉ có một vài input thất bại, cân nhắc tách input lỗi để xử lý riêng, đồng thời giữ liên kết giữa vector và tài liệu nguồn.

### Quan sát vận hành

Các chỉ số nên theo dõi gồm:

- Số request và số input được embedding.
- Số token hoặc usage do provider báo cáo, nếu có.
- Latency trung bình và percentile cao.
- Tỷ lệ lỗi theo loại lỗi và provider.
- Tỷ lệ retry, rate limit và timeout.
- Chi phí ước tính theo model/profile.
- Số vector sai chiều hoặc không hợp lệ bị từ chối.

Log nên có request/correlation ID, model profile và batch size để truy vết. Tránh ghi API key, token xác thực hoặc toàn bộ nội dung tài liệu nhạy cảm vào log.

## 8. Kiểm thử hợp đồng EmbeddingModel

Kiểm thử nên xác nhận ứng dụng dùng hợp đồng đúng cách mà không phụ thuộc mạng hoặc tài khoản của nhà cung cấp trong mọi test.

### Unit test với mock

Có thể mock EmbeddingModel để kiểm tra lớp dịch vụ truyền đúng nội dung và xử lý kết quả:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.springframework.ai.embedding.EmbeddingModel;

class TextEmbeddingServiceTest {

    @Test
    void delegatesTextToEmbeddingModel() {
        EmbeddingModel model = org.mockito.Mockito.mock(EmbeddingModel.class);
        float[] expected = new float[] {0.1f, 0.2f, 0.3f};
        when(model.embed("spring ai")).thenReturn(expected);

        TextEmbeddingService service = new TextEmbeddingService(model);
        assertArrayEquals(expected, service.embedOne("spring ai"));
        verify(model).embed("spring ai");
    }
}
~~~

Test này kiểm tra việc ủy quyền và kết quả trả về. Nó không kiểm tra chất lượng ngữ nghĩa của model hoặc giao tiếp mạng với provider.

### Integration test với implementation thật

Một nhóm test tích hợp riêng nên xác minh:

- Cấu hình model và thông tin xác thực hợp lệ.
- Request thực tế được provider chấp nhận.
- Vector trả về có số chiều đúng.
- Batch response ghép đúng thứ tự input theo hợp đồng implementation.
- Options như model hoặc dimensions được áp dụng đúng khi provider hỗ trợ.
- Timeout và lỗi provider được xử lý theo chính sách ứng dụng.

Test tích hợp có thể dùng tài khoản thử nghiệm hoặc model chạy cục bộ. Không nên làm test đơn vị phụ thuộc vào dịch vụ từ xa vì kết quả sẽ bị ảnh hưởng bởi mạng, quota và trạng thái nhà cung cấp.

### Kiểm thử chất lượng embedding

Kiểm tra vector có số chiều đúng chưa đủ để kết luận mô hình phù hợp. Hãy dùng tập cặp câu hoặc tập truy vấn-tài liệu có nhãn để đo khả năng phân biệt nội dung liên quan. Khi đổi model hoặc revision, so sánh Recall@k, MRR hoặc nDCG trên cùng bộ dữ liệu.

Không nên kiểm tra vector bằng cách yêu cầu các giá trị số phải bằng chính xác giữa các lần gọi nếu provider không cam kết tính quyết định và tính ổn định bit-for-bit. Nên kiểm tra cấu trúc, tính hữu hạn, số chiều và chất lượng theo metric nghiệp vụ.

## 9. Quan hệ giữa EmbeddingModel và VectorStore

EmbeddingModel tạo vector. VectorStore quản lý việc lưu trữ vector, tài liệu và metadata, sau đó cung cấp các thao tác tìm kiếm tương đồng. Trong luồng tích hợp thông thường, VectorStore được cấu hình với một EmbeddingModel để embedding tài liệu khi thêm và embedding câu hỏi khi tìm kiếm.

~~~java
vectorStore.add(documents);

List<Document> results = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(5)
        .build()
);
~~~

Đoạn mã thể hiện hai thao tác ở tầng VectorStore. Ứng dụng không cần tự gọi EmbeddingModel.embed(...) cho từng thao tác nếu implementation VectorStore đã quản lý bước embedding. Nếu ứng dụng tự embedding và ghi vector qua API cấp thấp, phải bảo đảm query đi qua cùng embedding profile và cùng quy tắc xử lý.

Không nên cấu hình ingestion và query bằng hai EmbeddingModel độc lập chỉ vì cả hai trả về cùng số chiều. Chúng phải là cùng model/configuration hoặc cặp encoder được huấn luyện để tương thích. Khi thay đổi model, cần embedding lại tài liệu hoặc duy trì index riêng cho profile mới.

## 10. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Gọi trực tiếp API provider ở nhiều lớp nghiệp vụ | Phụ thuộc SDK, schema và lỗi riêng của nhà cung cấp lan rộng | Đặt adapter sau EmbeddingModel hoặc interface nội bộ |
| Chỉ lấy float[] rồi bỏ response metadata | Mất thông tin usage hoặc metadata hữu ích cho vận hành | Dùng request/response khi cần theo dõi chi tiết |
| Giả định mọi provider hỗ trợ cùng options | Cấu hình có thể bị bỏ qua hoặc bị từ chối | Kiểm tra khả năng của implementation cụ thể |
| Gửi batch không giới hạn | Rate limit, timeout hoặc payload quá lớn | Chia batch theo giới hạn input/token |
| Không kiểm tra số chiều | Vector không phù hợp schema hoặc profile | Xác minh dimensions trước khi ghi kho |
| Retry mọi lỗi | Tăng chi phí và làm nặng thêm lỗi cấu hình | Phân loại lỗi, retry có giới hạn cho lỗi tạm thời |
| Dùng model khác cho truy vấn và tài liệu | Similarity không còn đáng tin cậy | Dùng profile tương thích và version hóa dữ liệu |
| Chỉ mock trong mọi cấp kiểm thử | Không phát hiện lỗi cấu hình hoặc giao tiếp provider | Bổ sung integration test có kiểm soát |

## Ghi nhớ

- EmbeddingModel là hợp đồng Spring AI chuyên biệt cho việc chuyển văn bản thành vector.
- EmbeddingModel liên hệ với generic Model<I, O> thông qua cặp EmbeddingRequest và EmbeddingResponse.
- Phương thức embed(...) thuận tiện khi chỉ cần vector; request/response hữu ích khi cần options và metadata.
- Model API của Spring AI là abstraction Java; API của provider là giao diện cụ thể ở tầng tích hợp bên dưới.
- Không phải mọi implementation hỗ trợ cùng options, usage fields hoặc giới hạn batch.
- VectorStore có thể sử dụng EmbeddingModel cho cả ingestion và query; hai phía phải dùng embedding profile tương thích.
- Kiểm thử cần bao gồm unit test, integration test có kiểm soát và đánh giá chất lượng retrieval.
- Theo dõi latency, usage, lỗi, quota và chi phí để vận hành pipeline embedding ổn định.
