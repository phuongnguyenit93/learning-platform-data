# Dùng EmbeddingModel giả với vector xác định để kiểm tra logic

Trong ứng dụng Spring AI, EmbeddingModel chuyển văn bản thành vector số để các thành phần phía sau có thể so sánh mức tương đồng, xếp hạng kết quả hoặc đưa vector vào VectorStore. Khi kiểm thử những logic này, gọi embedding model thật cho mọi test thường làm kết quả phụ thuộc vào mạng, thông tin xác thực, giới hạn API, phiên bản model và dữ liệu đầu vào. Một test double trả về vector cố định giúp kiểm soát đầu vào của thuật toán và làm cho kết quả kiểm thử lặp lại được.

Bài học này thuộc module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**. Module tập trung vào việc tạo embedding, lưu vector, tìm kiếm theo mức tương đồng ngữ nghĩa bằng EmbeddingModel và VectorStore, xử lý tài liệu, chunking, metadata/filter, tích hợp PGvector, đánh giá chất lượng truy xuất và tối ưu chi phí tìm kiếm. Trong phạm vi đó, vector xác định là công cụ để kiểm tra phần logic do ứng dụng kiểm soát: cách tính similarity, áp dụng ngưỡng, xếp hạng, xử lý dữ liệu biên và phối hợp các thành phần.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Giải thích vì sao unit test không nên phụ thuộc vào embedding provider thật.
- Tạo một EmbeddingModel test double trả về vector xác định theo nội dung đầu vào.
- Thiết kế vector nhỏ, dễ tính để kiểm tra các trường hợp gần nhau, trực giao và ngược hướng.
- Kiểm thử logic cosine similarity, ngưỡng chấp nhận và xử lý vector không hợp lệ.
- Chọn đúng ranh giới giữa unit test, kiểm thử adapter VectorStore và kiểm thử với embedding model thật.

## Vì sao cần vector xác định?

Một embedding model thật có thể trả về vector nhiều chiều. Kết quả được tạo bởi model đã huấn luyện, tokenizer, cấu hình và phiên bản cụ thể. Khi gọi provider trong unit test, bài kiểm thử có thể gặp một số vấn đề:

1. **Kết quả khó cô lập:** nếu model hoặc cấu hình thay đổi, vector có thể thay đổi dù logic nghiệp vụ không đổi.
2. **Phụ thuộc môi trường:** test cần API key, mạng, dịch vụ ngoài và có thể bị giới hạn tốc độ.
3. **Chi phí và thời gian:** mỗi lần chạy test có thể tạo request tính phí và làm chậm vòng phản hồi.
4. **Khó tạo dữ liệu biên:** không dễ yêu cầu model thật tạo ra một vector có cosine similarity chính xác bằng 0, 0.8 hoặc -1.
5. **Khó chẩn đoán lỗi:** khi assertion sai, nguyên nhân có thể nằm ở provider, dữ liệu, cấu hình hoặc thuật toán của ứng dụng.

Một test double loại bỏ các biến số đó. Test định nghĩa trước ánh xạ từ văn bản sang vector, sau đó kiểm tra kết quả mà thuật toán phải tạo ra. Cùng một input luôn nhận cùng một vector nên lỗi có thể tái hiện ổn định.

Test double không chứng minh embedding model thật hiểu đúng ngữ nghĩa. Nó chứng minh ứng dụng xử lý đúng vector mà nó nhận được. Chất lượng ngữ nghĩa của model vẫn cần được đánh giá bằng bộ dữ liệu và kiểm thử riêng.

## Chọn loại test double phù hợp

Các thuật ngữ thường được dùng gần nhau nhưng có mục đích hơi khác:

| Loại | Cách hoạt động | Khi nên dùng |
|---|---|---|
| Stub | Trả về kết quả đã định nghĩa cho input cụ thể | Kiểm tra logic với vector cố định |
| Mock | Có thể cấu hình kết quả và xác minh lời gọi | Kiểm tra ứng dụng gọi embed đúng dữ liệu, đúng số lần |
| Fake | Có một triển khai thay thế hoạt động được, thường đơn giản hơn triển khai thật | Kiểm tra nhiều tương tác trong môi trường kiểm thử |
| Embedding provider thật | Gọi model thực tế | Đánh giá chất lượng embedding hoặc kiểm thử chấp nhận có kiểm soát |

Với unit test, một Mockito mock được cấu hình để trả về vector cố định thường là đủ. Về hành vi, nó đang đóng vai trò stub; Mockito còn cho phép xác minh tương tác khi điều đó có ý nghĩa.

Không nên xây một thuật toán embedding giả có vẻ giống model thật nếu mục tiêu chỉ là kiểm tra logic nghiệp vụ. Một bảng ánh xạ rõ ràng từ văn bản sang vector sẽ dễ đọc và ít tạo ra giả định sai hơn.

## Thiết kế bộ vector kiểm thử

Dùng vector ba chiều giúp nhìn thấy quan hệ hình học mà không cần đọc một dãy số dài. Giả sử vector truy vấn là:

`q = [1, 0, 0]`

Có thể định nghĩa ba vector mẫu:

| Trường hợp | Vector | Cosine với q | Ý nghĩa trong test |
|---|---|---:|---|
| Gần truy vấn | [0.8, 0.6, 0] | 0.8 | Nằm trên ngưỡng 0.75 |
| Trực giao | [0, 1, 0] | 0 | Không cùng hướng |
| Ngược hướng | [-1, 0, 0] | -1 | Hướng đối lập |

Cosine similarity được tính theo công thức:

`cos(a, b) = (Σᵢ aᵢ × bᵢ) / (√(Σᵢ aᵢ²) × √(Σᵢ bᵢ²))`

Với q và vector gần truy vấn:

`cos([1, 0, 0], [0.8, 0.6, 0]) = 0.8`

Vì vậy, nếu ngưỡng là 0.75, test phải chấp nhận vector gần truy vấn và từ chối vector trực giao.

Các vector trên chỉ là dữ liệu toán học để kiểm tra thuật toán. Chúng không đại diện cho embedding thực của một câu tiếng Việt hay tiếng Anh. Khi kiểm thử với một VectorStore có ràng buộc số chiều, vector fixture phải có đúng số chiều mà schema hoặc cấu hình store yêu cầu. Vector ba chiều phù hợp với unit test thuật toán; nó thường không phù hợp với một bảng PGvector đã khai báo số chiều lớn hơn.

## Ví dụ: kiểm thử logic similarity bằng EmbeddingModel giả

Giả sử ứng dụng có một chính sách đơn giản: nhận hai đoạn văn, tạo embedding cho mỗi đoạn và xác định chúng có đủ tương đồng hay không. Đây là logic thuộc ứng dụng, nên ta có thể kiểm tra bằng cách thay EmbeddingModel bằng một test double.

### Logic cần kiểm thử

Ví dụ dưới đây dùng API embed(String) của EmbeddingModel. Lớp SimilarityGate giữ ngưỡng nghiệp vụ và tính cosine similarity. Trong ứng dụng thực tế, logic này có thể nằm trong service chuyên trách hoặc một thành phần domain tương đương.

~~~java
import org.springframework.ai.embedding.EmbeddingModel;

public final class SimilarityGate {

    private final EmbeddingModel embeddingModel;
    private final double threshold;

    public SimilarityGate(EmbeddingModel embeddingModel, double threshold) {
        if (!Double.isFinite(threshold) || threshold < -1.0 || threshold > 1.0) {
            throw new IllegalArgumentException("threshold must be between -1 and 1");
        }
        this.embeddingModel = embeddingModel;
        this.threshold = threshold;
    }

    public boolean isMatch(String query, String candidate) {
        float[] queryVector = embeddingModel.embed(query);
        float[] candidateVector = embeddingModel.embed(candidate);
        return cosineSimilarity(queryVector, candidateVector) >= threshold;
    }

    static double cosineSimilarity(float[] left, float[] right) {
        if (left == null || right == null) {
            throw new IllegalArgumentException("vectors must not be null");
        }
        if (left.length == 0 || left.length != right.length) {
            throw new IllegalArgumentException("vectors must have the same non-zero dimension");
        }

        double dot = 0.0;
        double leftNormSquared = 0.0;
        double rightNormSquared = 0.0;

        for (int i = 0; i < left.length; i++) {
            if (!Float.isFinite(left[i]) || !Float.isFinite(right[i])) {
                throw new IllegalArgumentException("vector values must be finite");
            }

            dot += (double) left[i] * right[i];
            leftNormSquared += (double) left[i] * left[i];
            rightNormSquared += (double) right[i] * right[i];
        }

        // Quy ước của ví dụ: vector zero có similarity bằng 0.
        if (leftNormSquared == 0.0 || rightNormSquared == 0.0) {
            return 0.0;
        }

        double denominator = Math.sqrt(leftNormSquared) * Math.sqrt(rightNormSquared);
        double similarity = dot / denominator;

        // Giới hạn sai số làm tròn ở hai đầu khoảng cosine.
        return Math.max(-1.0, Math.min(1.0, similarity));
    }
}
~~~

Trong ví dụ này, vector zero được quy ước có similarity bằng 0. Đây là một quyết định nghiệp vụ cần được thống nhất. Một hệ thống khác có thể chọn từ chối vector zero bằng exception hoặc đánh dấu bản ghi là không hợp lệ. Điều quan trọng là hành vi đó phải được xác định và kiểm thử.

### Tạo EmbeddingModel test double

Dùng Mockito để tạo model thay thế. Mỗi chuỗi được ánh xạ đến một vector đã định nghĩa. thenAnswer trả về bản sao của vector để mã được kiểm thử không thể vô tình sửa dữ liệu fixture dùng cho lần gọi sau.

~~~java
import org.springframework.ai.embedding.EmbeddingModel;

import java.util.Map;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

final class FixedEmbeddingModels {

    private FixedEmbeddingModels() {
    }

    static EmbeddingModel from(Map<String, float[]> vectors) {
        EmbeddingModel model = mock(EmbeddingModel.class);

        vectors.forEach((text, vector) ->
            when(model.embed(text)).thenAnswer(invocation -> vector.clone())
        );

        return model;
    }
}
~~~

Đây là một stub có giao diện EmbeddingModel. Nó chỉ hỗ trợ những input được khai báo trong map. Nếu code gọi embed với một chuỗi chưa được cấu hình, Mockito sẽ trả về giá trị mặc định của kiểu trả về, thường là null đối với mảng. Test sẽ thất bại sớm khi logic sử dụng kết quả đó. Có thể bổ sung một câu trả lời mặc định ném exception nếu nhóm muốn thông báo input thiếu fixture rõ ràng hơn.

### Viết unit test

Bài test sử dụng các vector ba chiều đã chọn. Không có request nào được gửi đến embedding provider.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.ai.embedding.EmbeddingModel;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

class SimilarityGateTest {

    @Test
    void acceptsCandidateAboveThresholdAndRejectsOrthogonalCandidate() {
        EmbeddingModel model = FixedEmbeddingModels.from(Map.of(
            "truy vấn", new float[]{1.0f, 0.0f, 0.0f},
            "tài liệu gần", new float[]{0.8f, 0.6f, 0.0f},
            "tài liệu khác", new float[]{0.0f, 1.0f, 0.0f}
        ));

        SimilarityGate gate = new SimilarityGate(model, 0.75);

        assertTrue(gate.isMatch("truy vấn", "tài liệu gần"));
        assertFalse(gate.isMatch("truy vấn", "tài liệu khác"));

        verify(model, times(2)).embed("truy vấn");
        verify(model).embed("tài liệu gần");
        verify(model).embed("tài liệu khác");
    }

    @Test
    void returnsZeroWhenOneVectorIsZero() {
        double similarity = SimilarityGate.cosineSimilarity(
            new float[]{0.0f, 0.0f},
            new float[]{1.0f, 0.0f}
        );

        assertEquals(0.0, similarity, 1.0e-9);
    }

    @Test
    void rejectsVectorsWithDifferentDimensions() {
        assertThrows(
            IllegalArgumentException.class,
            () -> SimilarityGate.cosineSimilarity(
                new float[]{1.0f, 0.0f},
                new float[]{1.0f, 0.0f, 0.0f}
            )
        );
    }

    @Test
    void rejectsNonFiniteVectorValues() {
        assertThrows(
            IllegalArgumentException.class,
            () -> SimilarityGate.cosineSimilarity(
                new float[]{Float.NaN, 0.0f},
                new float[]{1.0f, 0.0f}
            )
        );
    }
}
~~~

Test đầu tiên xác minh hai nhánh nghiệp vụ với cùng một truy vấn. Test thứ hai và thứ ba cố định hành vi ở dữ liệu biên: vector zero và vector không cùng số chiều. Test cuối xác minh dữ liệu chứa NaN không làm phép tính âm thầm trả về một kết quả không sử dụng được.

Nếu chỉ cần kiểm tra ngưỡng, không nhất thiết phải xác minh mọi lời gọi Mockito. Hãy dùng verify khi việc gọi đúng input hoặc đúng số lần là một phần của hợp đồng cần bảo vệ. Tránh xác minh chi tiết nội bộ không ảnh hưởng đến hành vi mà người dùng hoặc thành phần gọi đang phụ thuộc.

## Mở rộng kiểm thử cho xếp hạng và ngưỡng

Khi ứng dụng xếp hạng nhiều kết quả, fixture nên có các vector tạo ra thứ tự similarity đã biết. Ví dụ, với truy vấn [1, 0, 0], các vector [0.9, 0.4359, 0] và [0.6, 0.8, 0] tạo ra mức tương đồng xấp xỉ 0.9 và 0.6. Test có thể xác minh tài liệu thứ nhất được xếp trước tài liệu thứ hai.

Nên có test riêng cho các trường hợp:

- Giá trị similarity nằm ngay dưới ngưỡng.
- Giá trị similarity bằng ngưỡng.
- Giá trị similarity nằm ngay trên ngưỡng.
- Hai vector cùng hướng nhưng độ lớn khác nhau.
- Hai vector trực giao hoặc ngược hướng.
- Vector rỗng, vector zero, sai số chiều hoặc chứa NaN/infinity.
- Danh sách kết quả rỗng và trường hợp có nhiều kết quả bằng điểm.

Cosine similarity không phụ thuộc độ lớn của vector, vì vậy [1, 0] và [5, 0] có cosine bằng 1. Nếu logic nghiệp vụ sử dụng khoảng cách Euclidean, dot product hoặc metric do VectorStore cung cấp, hãy tạo fixture và assertion theo đúng metric đó. Không được dùng kỳ vọng cosine để kiểm thử một thuật toán khác.

Với ngưỡng, cần kiểm tra chính xác quy tắc so sánh. Điều kiện >= 0.75 khác với > 0.75 tại điểm biên. Chọn quy tắc theo yêu cầu nghiệp vụ và thể hiện bằng tên test rõ ràng.

## Dùng EmbeddingModel giả khi kiểm thử VectorStore

Khi ứng dụng gọi EmbeddingModel trực tiếp, có thể thay model trong unit test như ví dụ trên. Nhưng trong nhiều kiến trúc Spring AI, service chỉ gọi VectorStore; chính implementation của VectorStore chịu trách nhiệm tạo embedding cho nội dung cần thêm hoặc truy vấn. Khi đó, test phải đặt test double ở đúng ranh giới mà VectorStore sử dụng.

Có hai hướng kiểm thử:

1. **Kiểm thử service bằng VectorStore mock:** cấu hình kết quả similarity search đã biết để kiểm tra service xử lý kết quả, metadata, filter và quy tắc nghiệp vụ ra sao. Bài test này không xác minh cách VectorStore lưu hoặc tìm vector.
2. **Kiểm thử adapter/store thật với EmbeddingModel giả:** khởi tạo implementation VectorStore cần kiểm tra, truyền EmbeddingModel test double vào cấu hình của adapter, rồi kiểm tra thao tác add/search trên backend kiểm thử. Cách này xác minh luồng tích hợp từ văn bản đến vector và truy xuất.

Nếu backend là PGvector, kiểm thử adapter nên dùng cơ sở dữ liệu kiểm thử có extension và schema tương ứng, chẳng hạn một PostgreSQL Testcontainer được cấu hình cho PGvector. Test double chỉ thay phần tạo embedding; database vẫn thực hiện lưu trữ và tìm kiếm. Khi bảng vector được khai báo với số chiều cố định, vector trả về từ test double phải khớp chính xác số chiều đó. Một fixture ba chiều sẽ bị từ chối nếu cột vector yêu cầu số chiều lớn hơn.

Một số adapter hoặc cấu hình có thể đọc cả thông tin số chiều từ EmbeddingModel. Nếu vậy, test double phải cung cấp giá trị dimensions() phù hợp với vector fixture và schema. Hãy kiểm tra hợp đồng của implementation VectorStore đang dùng trong phiên bản Spring AI của dự án trước khi cấu hình phần này.

Luồng kiểm thử có thể hình dung như sau:

~~~mermaid
flowchart TD
    A[Test case] --> B[EmbeddingModel test double]
    B --> C[Vector xác định]
    C --> D[Logic ứng dụng hoặc VectorStore adapter]
    D --> E[Assertion về similarity, thứ hạng hoặc kết quả truy xuất]
    F[Embedding provider thật] -.-> G[Kiểm thử chất lượng riêng]
~~~

Không nên dùng một unit test với VectorStore mock để kết luận rằng PGvector đã lưu đúng vector hoặc truy vấn đúng thứ tự. Ngược lại, không cần khởi động database và provider thật cho một phép kiểm tra ngưỡng đơn giản.

## Tổ chức fixture để test dễ bảo trì

Khi số lượng test tăng, nên gom vector vào các fixture có tên theo ý nghĩa của tình huống, ví dụ queryVector, closeCandidateVector, orthogonalCandidateVector và zeroVector. Tên fixture giúp người đọc hiểu mục đích mà không cần tự tính lại mọi thành phần.

Có thể tạo một factory nhỏ để xây dựng EmbeddingModel test double cho từng test. Factory nên giữ hành vi đơn giản:

- Ánh xạ input rõ ràng sang vector.
- Trả bản sao của mảng để tránh chia sẻ trạng thái có thể thay đổi.
- Báo lỗi dễ hiểu khi input chưa được khai báo.
- Không tạo dữ liệu ngẫu nhiên.
- Không gọi mạng hoặc đọc credential.
- Không âm thầm trả vector mặc định cho mọi input.

Không nên dùng chung một map mutable cho nhiều test chạy song song. Nếu fixture cần được tái sử dụng, hãy tạo mới theo test hoặc dùng dữ liệu bất biến và không sửa mảng vector sau khi cấu hình. Mảng Java có thể bị thay đổi dù biến tham chiếu được khai báo final.

Nếu một test cần nhiều văn bản khác nhau nhưng có vector giống nhau, vẫn nên khai báo rõ từng input. Điều này giúp test thể hiện chính xác dữ liệu mà service phải gửi vào model và giúp Mockito phát hiện trường hợp ứng dụng truyền nhầm chuỗi.

## Những lỗi thường gặp

**Dùng vector có số chiều không khớp.** Thuật toán cosine yêu cầu hai vector cùng số chiều. VectorStore còn có thể yêu cầu số chiều đúng bằng cấu hình index hoặc cột lưu trữ. Kiểm tra cả hai ràng buộc ở đúng lớp kiểm thử.

**Chỉ kiểm tra vector giống hệt nhau.** Nếu mọi fixture đều là [1, 0, 0], test chỉ chứng minh trường hợp similarity bằng 1. Hãy bổ sung vector trực giao, ngược hướng, gần ngưỡng và vector zero.

**Nhầm vector giả với chất lượng ngữ nghĩa.** Một fixture gán câu “thời tiết hôm nay” cho [1, 0, 0] và câu “dự báo mưa” cho [0.8, 0.6, 0] không chứng minh model thật hiểu hai câu này giống nhau. Nó chỉ kiểm tra logic xử lý hai vector có quan hệ toán học như vậy.

**Để test vô tình gọi model thật.** Kiểm tra dependency injection trong test context. Nếu có nhiều bean EmbeddingModel, cấu hình test phải chọn đúng bean thay thế, ví dụ bằng @Primary trong cấu hình kiểm thử hoặc import cấu hình test một cách tường minh. Không để test phụ thuộc vào thứ tự khởi tạo bean.

**Dùng quá nhiều SpringBootTest cho unit test.** Với logic thuần như tính cosine và áp dụng threshold, khởi động toàn bộ application context làm test chậm và tăng số cấu hình phải duy trì. Tạo service trực tiếp bằng test double là đủ. Chỉ dùng SpringBootTest khi cần xác minh wiring, cấu hình hoặc hành vi tích hợp của context.

**Mock cả VectorStore khi mục tiêu là kiểm tra persistence.** Mock có thể kiểm tra service gọi add hoặc similaritySearch, nhưng không thể chứng minh dữ liệu được ghi và truy xuất đúng trong backend. Hãy dùng adapter thật cùng backend kiểm thử cho mục tiêu đó.

**Không cố định quy ước cho dữ liệu bất thường.** Vector zero, sai chiều, NaN và infinity cần có hành vi được định nghĩa. Nếu không, test có thể bỏ qua một lỗi dữ liệu và để nó xuất hiện ở tầng truy xuất.

## Chiến lược kiểm thử theo tầng

Một bộ kiểm thử cân bằng nên chia trách nhiệm rõ ràng:

| Tầng | Thành phần được kiểm tra | EmbeddingModel | Backend |
|---|---|---|---|
| Unit test thuật toán | Similarity, threshold, ranking | Stub/mock với vector cố định | Không cần |
| Unit test service | Quy tắc nghiệp vụ, xử lý kết quả | Test double nếu service gọi trực tiếp | VectorStore mock nếu cần cô lập |
| Integration test adapter | Tạo vector, ghi và truy vấn | Test double có số chiều phù hợp | Backend kiểm thử thật |
| Model evaluation | Chất lượng ngữ nghĩa, recall, ranking thực tế | Provider/model thật | Bộ dữ liệu đánh giá và store phù hợp |
| End-to-end test | Luồng ứng dụng hoàn chỉnh | Cấu hình tích hợp được kiểm soát | Hạ tầng kiểm thử đầy đủ |

Test double phù hợp nhất ở những tầng cần tính lặp lại và khả năng kiểm soát. Khi đánh giá model thật, cần ghi nhận tên model, phiên bản, cấu hình, bộ dữ liệu và metric để có thể giải thích kết quả giữa các lần chạy. Có thể chạy nhóm kiểm thử này ít thường xuyên hơn unit test và quản lý credential qua cấu hình môi trường kiểm thử.

## Quy trình áp dụng vào dự án

Khi thêm kiểm thử cho một luồng embedding trong module Spring AI, hãy thực hiện theo thứ tự:

1. Xác định thành phần đang gọi EmbeddingModel trực tiếp hay thông qua VectorStore.
2. Xác định hành vi cần bảo vệ: mapping văn bản, tính similarity, threshold, ranking, metadata filter hay persistence.
3. Chọn test double tại ranh giới phù hợp; tránh thay thế những thành phần mà test cần xác minh.
4. Tạo vector fixture có số chiều đúng với tầng kiểm thử và chọn giá trị tạo ra kết quả dễ tính.
5. Viết assertion cho trường hợp thành công, thất bại và dữ liệu biên.
6. Xác minh test không gọi provider thật và chạy lặp lại vẫn có cùng kết quả.
7. Bổ sung integration test hoặc model evaluation riêng nếu mục tiêu bao gồm backend hoặc chất lượng ngữ nghĩa.

Sau khi test chạy ổn định, khi thuật toán hoặc cấu hình threshold thay đổi, các vector fixture sẽ giúp xác định chính xác hành vi nào đã thay đổi. Nếu test thất bại, có thể đối chiếu input, vector và metric trước khi điều tra các thành phần bên ngoài.

## Kết luận

EmbeddingModel giả với vector xác định giúp kiểm thử logic embedding theo cách nhanh, có thể lặp lại và dễ chẩn đoán. Hãy dùng vector nhỏ, có quan hệ toán học rõ ràng để kiểm tra similarity, threshold, ranking và dữ liệu biên. Khi chuyển sang kiểm thử VectorStore, giữ đúng số chiều và dùng backend kiểm thử thật nếu cần xác minh persistence. Cuối cùng, đánh giá chất lượng ngữ nghĩa của embedding model bằng một bộ kiểm thử riêng có model và dữ liệu được kiểm soát.

