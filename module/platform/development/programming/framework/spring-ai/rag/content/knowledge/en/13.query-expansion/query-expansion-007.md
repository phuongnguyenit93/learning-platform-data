# Loại truy vấn trùng hoặc làm sai lệch ý định

Query expansion tạo thêm các cách diễn đạt hoặc góc nhìn tìm kiếm từ một câu hỏi ban đầu. Kỹ thuật này có thể cải thiện recall khi người dùng dùng từ khác với tài liệu, câu hỏi quá ngắn hoặc thông tin cần tìm được mô tả bằng nhiều thuật ngữ. Tuy nhiên, nếu tạo quá nhiều biến thể, hệ thống có thể sinh các truy vấn gần như giống nhau hoặc vô tình đổi ý định. Các truy vấn trùng làm lãng phí lượt tìm kiếm; truy vấn sai lệch có thể kéo về tài liệu không liên quan và khiến mô hình trả lời một câu hỏi mà người dùng chưa từng đặt ra.

Trong **SPRING_AI_RAG**, query expansion nằm trước bước embedding và vector retrieval. Ứng dụng có thể tạo nhiều biến thể từ query gốc, tìm kiếm từng biến thể, sau đó hợp nhất và xếp hạng các tài liệu. Chất lượng phụ thuộc vào việc giữ đúng ràng buộc của câu hỏi, loại bỏ biến thể trùng, kiểm soát phạm vi tìm kiếm và hợp nhất kết quả có thể truy vết. Bài này tập trung vào cách phát hiện truy vấn trùng hoặc làm sai lệch ý định, cách lọc trước khi retrieval và cách đánh giá lợi ích thực tế của expansion.

## 1. Vì sao cần kiểm soát query expansion?

Giả sử người dùng hỏi:

> Làm sao hủy gói dịch vụ trước ngày gia hạn? Tôi không muốn bị tính phí kỳ tiếp theo.

Các biến thể phù hợp có thể là:

- Cách hủy đăng ký trước ngày gia hạn để tránh bị tính phí kỳ mới.
- Quy trình chấm dứt gói dịch vụ trước chu kỳ thanh toán tiếp theo.
- Làm thế nào tắt tự động gia hạn của gói dịch vụ?

Các biến thể này dùng cách diễn đạt khác nhau nhưng vẫn giữ mục tiêu: hủy trước gia hạn để tránh khoản phí tiếp theo.

Một số biến thể không phù hợp:

- Cách yêu cầu hoàn tiền cho khoản phí đã thanh toán.
- Cách nâng cấp lên gói dịch vụ cao hơn.
- Cách hủy tài khoản và xóa toàn bộ dữ liệu cá nhân.

Những câu này có thể liên quan đến dịch vụ, thanh toán hoặc hủy bỏ, nhưng chúng thay đổi hành động hoặc kết quả mong muốn. Nếu đưa vào retrieval như các truy vấn tương đương, chúng có thể khiến context chứa chính sách hoàn tiền, nâng cấp hoặc xóa tài khoản thay vì quy trình tắt gia hạn.

Kiểm soát expansion cần đạt ba mục tiêu:

1. **Giữ nguyên ý định:** mỗi biến thể phải tìm cùng loại thông tin mà người dùng yêu cầu.
2. **Tăng độ bao phủ:** các biến thể nên bổ sung cách diễn đạt hoặc thuật ngữ có ích.
3. **Giảm lãng phí và nhiễu:** loại truy vấn trùng, truy vấn ngoài phạm vi và biến thể không mang thêm giá trị.

## 2. Phân biệt truy vấn trùng và truy vấn sai lệch

Hai loại lỗi này cần cách xử lý khác nhau.

| Loại | Dấu hiệu | Ví dụ so với query gốc | Hướng xử lý |
|---|---|---|---|
| Trùng chính xác | Chuỗi giống nhau sau chuẩn hóa | Hai lần sinh ra “cách tắt tự động gia hạn” | Giữ một bản |
| Trùng do định dạng | Khác hoa/thường, khoảng trắng hoặc dấu câu nhưng cùng câu | “Hủy gói dịch vụ?” và “hủy gói dịch vụ” | Chuẩn hóa rồi khử trùng |
| Trùng ngữ nghĩa | Từ khác nhau nhưng cùng mục tiêu và nội dung tìm kiếm | “tắt gia hạn tự động” và “ngừng tự động gia hạn” | Gom nhóm hoặc chỉ giữ biến thể đại diện |
| Bổ sung có ích | Cùng ý định nhưng mở rộng một thuật ngữ hoặc góc diễn đạt cần thiết | “hủy trước ngày gia hạn” và “tắt recurring billing trước kỳ tiếp theo” | Có thể giữ cả hai nếu tăng độ bao phủ |
| Lệch ý định | Thay đổi hành động, đối tượng, điều kiện hoặc kết quả | “hủy gói” thành “hoàn tiền” | Loại bỏ |
| Mâu thuẫn | Đảo phủ định, thời gian hoặc điều kiện | “trước ngày gia hạn” thành “sau ngày gia hạn” | Loại bỏ và ghi nhận lỗi |
| Quá rộng | Bỏ mất ràng buộc quan trọng | “tránh bị tính phí kỳ sau” thành “thanh toán dịch vụ” | Viết lại hoặc loại bỏ |

Không phải mọi truy vấn có độ tương đồng ngữ nghĩa cao đều là bản sao vô ích. Hai biến thể có thể gần nghĩa nhưng dùng thuật ngữ khác nhau, giúp tìm tài liệu từ hai cách tổ chức nội dung. Ngược lại, một biến thể có từ ngữ khác nhiều vẫn có thể sai ý định. Vì vậy, chỉ dùng cosine similarity giữa các embedding để quyết định giữ hay loại là chưa đủ; cần kiểm tra các ràng buộc nghiệp vụ của câu hỏi.

## 3. Xác định ý định và các ràng buộc phải bảo toàn

Trước khi tạo biến thể, hãy rút ra một “hợp đồng ý định” (intent contract) cho query gốc. Đây là tập thông tin mà mọi biến thể phải giữ nguyên.

| Thành phần | Câu hỏi kiểm tra | Ví dụ |
|---|---|---|
| Hành động | Người dùng muốn làm gì? | Hủy, tra cứu, so sánh, khôi phục |
| Đối tượng | Hành động áp dụng cho ai/cái gì? | Gói dịch vụ hiện tại, tài khoản, đơn hàng cụ thể |
| Mục tiêu | Kết quả mong muốn là gì? | Tránh phí kỳ tiếp theo |
| Phủ định | Người dùng không muốn điều gì? | Không bị tính phí, không xóa tài khoản |
| Điều kiện | Điều kiện bắt buộc nào phải giữ? | Trước ngày gia hạn |
| Thời gian | Mốc hoặc khoảng thời gian nào quan trọng? | Trước 30/06, trong chu kỳ hiện tại |
| Thực thể chính xác | ID, tên, phiên bản nào không được thay đổi? | `plan-pro`, `order-1024`, version 3 |
| Phạm vi | Loại dữ liệu hoặc nguồn nào được tìm? | Chính sách hủy gói, tenant hiện tại |
| Dạng câu trả lời | Người dùng cần loại kết quả nào? | Các bước thao tác, điều kiện, thời hạn |

Một biến thể được xem là hợp lệ khi không làm mất hoặc đảo ngược các thành phần quan trọng này. Ví dụ, “trước ngày gia hạn” không thể bị đổi thành “sau ngày gia hạn”; “hủy gói” không thể tự chuyển thành “xóa tài khoản”; “không muốn bị tính phí kỳ tiếp theo” không thể biến thành yêu cầu hoàn tiền khoản phí đã thanh toán.

Intent contract có thể được tạo bằng rule-based parser, bộ phân loại ý định hoặc LLM. Dù dùng cách nào, với thông tin quan trọng như ID, ngày, số tiền, phủ định và phạm vi tenant, ứng dụng nên trích xuất và xác nhận bằng logic có cấu trúc thay vì chỉ tin vào phần diễn giải tự do của mô hình.

## 4. Các nguồn tạo biến thể và rủi ro tương ứng

Query expansion có thể tạo biến thể theo nhiều cách:

- **Từ đồng nghĩa và thuật ngữ tương đương:** hữu ích khi tài liệu dùng từ chuyên môn khác với người dùng; rủi ro là từ gần nghĩa nhưng không hoàn toàn tương đương trong nghiệp vụ.
- **Diễn đạt lại câu:** hữu ích khi câu hỏi dài hoặc có cấu trúc hội thoại; rủi ro là mô hình tự bổ sung giả định.
- **Mở rộng acronym hoặc tên miền:** hữu ích với từ viết tắt; rủi ro là acronym có nhiều nghĩa.
- **Tách câu hỏi phức hợp thành sub-query:** hữu ích khi cần nhiều phần bằng chứng; rủi ro là sub-query bị mất điều kiện chung hoặc biến thành các mục tiêu riêng không được yêu cầu.
- **Tạo góc nhìn lexical/semantic:** hữu ích khi kết hợp vector search và keyword search; rủi ro là biến thể quá rộng hoặc chứa từ khóa gây nhiễu.

Không nên yêu cầu LLM “tạo càng nhiều truy vấn càng tốt”. Prompt cần yêu cầu giữ nguyên hành động, đối tượng, phủ định, thời gian và thực thể; chỉ thay đổi cách diễn đạt hoặc thuật ngữ có căn cứ. Giới hạn số lượng biến thể và yêu cầu đầu ra có cấu trúc để ứng dụng kiểm tra.

## 5. Quy trình lọc truy vấn trước khi retrieval

Một pipeline expansion có thể chia thành các bước độc lập:

```mermaid
flowchart TD
    A[Query gốc] --> B[Phân tích intent contract]
    B --> C[Tạo candidate queries]
    C --> D[Chuẩn hóa văn bản]
    D --> E[Loại trùng chính xác]
    E --> F[Kiểm tra thực thể, phủ định và điều kiện]
    F --> G[Đánh giá intent alignment]
    G --> H[Khử trùng lặp ngữ nghĩa]
    H --> I[Giới hạn số biến thể và giữ query gốc]
    I --> J[Retrieval theo phạm vi quyền]
    J --> K[Hợp nhất và xếp hạng kết quả]
```

Thứ tự có thể được điều chỉnh theo yêu cầu latency. Một số kiểm tra rẻ như loại trùng chính xác nên chạy trước; kiểm tra ngữ nghĩa hoặc dùng LLM làm judge chỉ nên áp dụng cho những trường hợp còn chưa rõ. Query gốc cần luôn được giữ lại như một nhánh retrieval hoặc fallback, trừ khi có lý do nghiệp vụ rõ ràng để không tìm bằng query gốc.

### 5.1. Chuẩn hóa và loại trùng chính xác

Trước khi so sánh, có thể chuẩn hóa khoảng trắng, chữ hoa/thường và một số dấu câu không có ý nghĩa. Cần thận trọng với dấu tiếng Việt, ký hiệu, mã nguồn và ID. Không bỏ dấu tiếng Việt hoặc xóa mọi dấu gạch nối vì các thao tác này có thể biến hai thực thể khác nhau thành cùng một chuỗi.

Ví dụ Java cho bước chuẩn hóa tối thiểu:

```java
import java.text.Normalizer;
import java.util.Locale;

static String normalizeForDuplicateCheck(String text) {
    String unicode = Normalizer.normalize(text, Normalizer.Form.NFC);
    return unicode
        .trim()
        .replaceAll("\\s+", " ")
        .toLowerCase(Locale.ROOT);
}
```

Đây chỉ là chuẩn hóa cơ bản. Không xóa dấu, không xóa chữ số hoặc identifier. Nếu dấu câu có ý nghĩa với câu hỏi như `C++`, `C#`, `>=` hoặc đường dẫn API, cần dùng quy tắc theo loại nội dung.

Sau chuẩn hóa, dùng set để giữ lần xuất hiện đầu tiên:

```java
List<String> removeExactDuplicates(List<String> queries) {
    Set<String> seen = new LinkedHashSet<>();
    List<String> unique = new ArrayList<>();

    for (String query : queries) {
        String key = normalizeForDuplicateCheck(query);
        if (!key.isBlank() && seen.add(key)) {
            unique.add(query.trim());
        }
    }
    return unique;
}
```

Giữ bản gốc đầu tiên giúp bảo toàn cách diễn đạt ban đầu trong khi loại các bản sao do model sinh ra. Trong hệ thống thật, cần lưu quan hệ giữa candidate và query gốc để truy vết.

### 5.2. Kiểm tra các ràng buộc quan trọng

Sau khi loại trùng chính xác, kiểm tra mỗi candidate có giữ được thực thể và điều kiện bắt buộc không. Có thể so sánh tập identifier, ngày, số, tên sản phẩm, trạng thái và dấu hiệu phủ định được trích xuất từ query gốc.

Ví dụ:

| Query gốc | Candidate | Kiểm tra |
|---|---|---|
| “Hủy trước 30/06 để tránh phí kỳ sau” | “Chấm dứt trước ngày 30/06 để không bị tính phí kỳ tiếp theo” | Giữ hành động, ngày và mục tiêu |
| Như trên | “Hủy sau 30/06 để được hoàn phí” | Sai mốc thời gian và đổi mục tiêu; loại |
| “Không xóa tài khoản, chỉ tắt gia hạn” | “Xóa tài khoản để ngừng gia hạn” | Đảo ngược ràng buộc; loại |
| “Kiểm tra order-1024” | “Kiểm tra order-1042” | ID thay đổi; loại |

Không phải mọi từ phủ định đều dễ nhận diện bằng cách tìm chuỗi `không`. Cần xét cấu trúc câu và phạm vi phủ định. Với các thao tác quan trọng, có thể yêu cầu LLM trả về các trường có cấu trúc rồi kiểm tra chúng bằng code; nếu không chắc, giữ query gốc và bỏ candidate thay vì chấp nhận biến thể mơ hồ.

### 5.3. Đánh giá mức độ giữ ý định

Một bộ đánh giá có thể nhận query gốc, intent contract và candidate, sau đó trả về:

- `same_intent`: candidate có cùng mục tiêu hay không.
- `preserved_constraints`: các điều kiện bắt buộc còn nguyên không.
- `added_assumptions`: candidate có thêm giả định không có căn cứ không.
- `reason`: lý do chấp nhận hoặc loại.

Ví dụ đầu ra nội bộ:

```json
{
  "same_intent": true,
  "preserved_constraints": true,
  "added_assumptions": false,
  "reason": "Giữ yêu cầu hủy trước ngày gia hạn để tránh phí kỳ tiếp theo"
}
```

LLM judge có thể hỗ trợ các trường hợp ngôn ngữ tự nhiên khó xác định bằng rule, nhưng không nên là lớp bảo mật duy nhất. Các điều kiện quan trọng như tenant, quyền, ID giao dịch và phạm vi thời gian vẫn cần kiểm tra bằng logic ứng dụng.

## 6. Khử trùng lặp ngữ nghĩa mà vẫn giữ độ đa dạng

Hai truy vấn có thể khác chữ nhưng cùng tìm một loại thông tin. Ví dụ “tắt gia hạn tự động” và “ngừng tự động gia hạn gói” gần như tương đương. Nếu cả hai đều được gửi tới vector store, chúng có thể trả về cùng tập chunk, làm tăng chi phí mà không tăng recall.

Có thể phát hiện nhóm gần trùng bằng nhiều tín hiệu:

- Similarity giữa embedding của các candidate query.
- Token overlap hoặc Jaccard similarity sau chuẩn hóa.
- Cùng intent label, cùng thực thể và cùng tập điều kiện.
- Kết quả retrieval của hai query có tỷ lệ giao nhau rất cao.

Không nên dùng một ngưỡng embedding phổ quát để loại mọi query gần nhau. Ngưỡng phụ thuộc model, ngôn ngữ và dữ liệu. Một cặp query có similarity cao vẫn có thể nhấn mạnh hai thuật ngữ quan trọng khác nhau. Cách an toàn là gom thành cluster, chọn một query đại diện và giữ thêm một candidate nếu nó có giá trị lexical hoặc ngữ nghĩa riêng đã được xác định.

Ví dụ chính sách chọn đại diện:

1. Ưu tiên query gốc.
2. Giữ một biến thể diễn đạt lại ngắn, rõ ràng nếu query gốc mơ hồ.
3. Giữ một biến thể chứa thuật ngữ miền nghiệp vụ nếu tài liệu dùng thuật ngữ đó.
4. Loại các biến thể còn lại nếu chúng không mở rộng phạm vi truy xuất hữu ích.

## 7. Không loại nhầm các biến thể bổ sung có ích

Mục tiêu của query expansion là mở rộng cách tìm, vì vậy khử trùng lặp quá mạnh cũng có hại. Hai truy vấn có thể cùng ý định nhưng tìm các cách diễn đạt khác nhau trong tài liệu.

Ví dụ query gốc: “Làm sao khôi phục quyền truy cập sau khi mất thiết bị xác thực?”. Các biến thể sau có thể bổ sung cho nhau:

- “Quy trình khôi phục tài khoản khi mất thiết bị MFA”.
- “Cách đăng ký lại authenticator sau khi mất điện thoại”.
- “Liên hệ bộ phận hỗ trợ để reset phương thức xác thực”.

Chúng có thể tìm thấy tài liệu dùng các thuật ngữ MFA, authenticator hoặc reset phương thức xác thực. Nếu loại hết vì similarity cao, recall có thể giảm. Cần phân biệt:

- **Trùng nội dung:** hai query gần như chắc chắn tìm cùng một phần tài liệu; thường chỉ cần một đại diện.
- **Bổ sung từ vựng:** query dùng thuật ngữ khác nhưng cùng ý định; có thể giữ nếu thuật ngữ xuất hiện trong kho.
- **Bổ sung khía cạnh:** query tìm một phần bằng chứng khác nhưng vẫn phục vụ cùng câu hỏi; giữ khi câu hỏi thực sự cần khía cạnh đó.
- **Mở rộng sai phạm vi:** query chuyển sang hành động hoặc mục tiêu khác; loại.

Đánh giá dựa trên ý định và kết quả retrieval thường đáng tin cậy hơn việc chỉ nhìn khoảng cách giữa các query.

## 8. Giới hạn số lượng truy vấn và chi phí

Nếu query gốc tạo ra (n) biến thể và mỗi biến thể chạy một lần vector search, chi phí retrieval có thể tăng gần tuyến tính theo số truy vấn. Nếu mỗi truy vấn còn gọi embedding model, số embedding request/token cũng tăng. Thêm LLM judge hoặc query rewriting sẽ phát sinh latency và chi phí bổ sung.

Một chính sách thực tế nên:

- Luôn giữ query gốc.
- Giới hạn số candidate được sinh.
- Loại trùng chính xác trước khi gọi các bước tốn chi phí.
- Chỉ dùng semantic deduplication hoặc LLM judge khi số candidate còn lại đủ lớn hoặc trường hợp có rủi ro.
- Dừng expansion khi candidate mới không thêm góc từ vựng hoặc nguồn hữu ích.
- Đặt timeout và giới hạn token cho bước sinh truy vấn.

Không có một số lượng biến thể tối ưu chung. Với câu hỏi đơn giản, query gốc cộng một hoặc hai biến thể có thể đủ; câu hỏi phức hợp có thể cần sub-query có cấu trúc. Hãy chọn bằng thí nghiệm trên tập câu hỏi thật, đồng thời đo chi phí trên mỗi câu trả lời đúng.

## 9. Hợp nhất kết quả retrieval từ nhiều query

Sau khi các query đã được lọc, hệ thống chạy retrieval riêng cho từng query. Cùng một chunk có thể xuất hiện trong nhiều danh sách. Cần hợp nhất để tránh đưa bản sao vào context.

Một số cách hợp nhất:

- **Deduplicate theo chunk ID:** nếu cùng một chunk xuất hiện nhiều lần, giữ một bản và ghi lại các query đã tìm thấy nó.
- **Gộp theo source và vị trí:** các chunk liền kề của cùng tài liệu có thể được hợp nhất có kiểm soát nếu cần đủ ngữ cảnh.
- **Reciprocal Rank Fusion (RRF):** kết hợp thứ hạng từ nhiều danh sách mà không cần giả định score của các query có cùng phân bố.
- **Reranking:** dùng một bước xếp hạng lại trên query gốc và các tài liệu ứng viên.

RRF có thể được mô tả bằng công thức:

\[
RRF(d) = \sum_{q \in Q} \frac{1}{k_0 + rank_q(d)}
\]

Trong đó (rank_q(d)) là thứ hạng của tài liệu (d) trong kết quả của query (q), còn (k_0) là hằng số làm giảm ảnh hưởng của thứ hạng đầu. Công thức chỉ là một cách hợp nhất thứ hạng; cần hiệu chỉnh số lượng ứng viên và tham số theo dữ liệu. Không nên cộng trực tiếp cosine score của các query khác nhau nếu chưa xác nhận score có cùng thang đo.

Khi hợp nhất, giữ metadata truy vết như `matched_query_ids`, `source_id`, `chunk_id`, vị trí và score gốc. Điều này giúp biết tài liệu được tìm thấy bởi query nào và hỗ trợ phân tích biến thể nào thực sự có ích.

## 10. Ví dụ triển khai pipeline có lọc candidate

Spring AI cung cấp các abstraction trong RAG để mở rộng query và tổ chức retrieval; tên package, interface và builder cụ thể có thể thay đổi theo phiên bản. Có thể dùng query expander có sẵn nếu phiên bản đang dùng cung cấp và đáp ứng nhu cầu, hoặc xây dựng bước lọc ở tầng ứng dụng. Ví dụ dưới đây minh họa mô hình dữ liệu và quy tắc lọc tùy chỉnh, không giả định đây là API built-in của Spring AI:

```java
import java.util.*;

record QueryCandidate(
    String id,
    String text,
    String intentKey,
    Set<String> entities,
    Set<String> constraints,
    boolean original
) {}

class CandidateFilter {

    List<QueryCandidate> filter(
            QueryCandidate original,
            List<QueryCandidate> generated) {

        Map<String, QueryCandidate> unique = new LinkedHashMap<>();
        unique.put(normalize(original.text()), original);

        for (QueryCandidate candidate : generated) {
            if (!candidate.intentKey().equals(original.intentKey())) {
                continue;
            }
            if (!candidate.entities().containsAll(original.entities())) {
                continue;
            }
            if (!candidate.constraints().containsAll(original.constraints())) {
                continue;
            }

            String key = normalize(candidate.text());
            unique.putIfAbsent(key, candidate);
        }

        return List.copyOf(unique.values());
    }

    private String normalize(String text) {
        return text.trim().replaceAll("\\s+", " ")
            .toLowerCase(Locale.ROOT);
    }
}
```

Đây là ví dụ khung. Trong ứng dụng thật, `intentKey`, `entities` và `constraints` phải được trích xuất bằng các thành phần phù hợp; không nên tự giả định rằng so sánh chuỗi đơn giản đủ để hiểu phủ định hoặc điều kiện. Ví dụ cũng cố ý giữ query gốc đầu tiên và dùng `putIfAbsent` để loại bản sao sau chuẩn hóa.

Sau khi lọc, có thể truy xuất từng query bằng `VectorStore`:

```java
List<Document> searchOne(VectorStore vectorStore, String queryText) {
    SearchRequest request = SearchRequest.builder()
        .query(queryText)
        .topK(5)
        .filterExpression(trustedFilterExpression)
        .build();

    return vectorStore.similaritySearch(request);
}
```

`trustedFilterExpression` phải được tạo từ security context đã xác thực ở phía server. Không cho candidate do LLM sinh tự thay đổi tenant, quyền, trạng thái hoặc phạm vi truy xuất. Khi chạy nhiều truy vấn, nên áp dụng concurrency limit và ngân sách tổng token để expansion không làm quá tải vector store hoặc embedding provider.

## 11. Bảo vệ ý định và quyền truy cập

Query expansion không được mở rộng quyền truy cập. Nếu query gốc được giới hạn vào tenant hiện tại hoặc một tài liệu cụ thể, mọi biến thể phải dùng cùng phạm vi quyền. LLM không được tự tạo filter để tìm trong tenant khác, bỏ điều kiện phân loại hoặc chuyển sang nguồn dữ liệu không được phép.

Các nguyên tắc cần giữ:

- Tạo metadata filter từ danh tính và quyền đã xác thực, không lấy từ candidate text.
- Giữ nguyên ID, mã giao dịch, tenant, khoảng thời gian và các điều kiện nghiệp vụ quan trọng.
- Xem nội dung query và candidate là dữ liệu không đáng tin cậy, không phải chỉ thị hệ thống.
- Không đưa toàn bộ lịch sử hoặc dữ liệu nhạy cảm vào prompt sinh biến thể nếu không cần.
- Ghi lại lý do candidate bị loại ở dạng metadata an toàn để có thể kiểm toán.
- Khi không chắc candidate có cùng ý định, giữ query gốc và bỏ candidate thay vì mở rộng phạm vi.

Đặc biệt, nếu câu hỏi có phủ định như “không xóa tài khoản” hoặc “không gửi dữ liệu ra ngoài”, phải kiểm tra candidate không đảo ngược phủ định. Các lỗi này có thể làm thay đổi hành động hoặc chính sách được áp dụng, không chỉ làm giảm chất lượng tìm kiếm.

## 12. Đánh giá expansion và phát hiện drift

Đánh giá query expansion cần đo cả chất lượng của biến thể và tác động cuối cùng tới retrieval. Nên chuẩn bị tập câu hỏi có nhãn, gồm câu hỏi đơn giản, câu hỏi dùng từ đồng nghĩa, câu hỏi đa ngôn ngữ, câu hỏi có ID/thời gian, câu hỏi có phủ định và câu hỏi ngoài phạm vi.

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Exact duplicate rate | Tỷ lệ candidate trùng sau chuẩn hóa |
| Semantic duplicate rate | Tỷ lệ candidate cùng nghĩa và không thêm giá trị tìm kiếm |
| Intent preservation rate | Tỷ lệ candidate giữ đúng mục tiêu và ràng buộc |
| Constraint violation rate | Tỷ lệ candidate làm mất hoặc thay đổi thực thể/điều kiện |
| Recall@k | Mức tăng khả năng tìm được nguồn chuẩn |
| Precision@k | Mức nhiễu do các truy vấn mở rộng tạo ra |
| Unique source coverage | Số nguồn độc lập hữu ích được tìm thấy |
| Empty-result rate | Tỷ lệ query không có kết quả phù hợp |
| Cost per useful answer | Chi phí retrieval/embedding/generation cho câu trả lời đạt yêu cầu |
| Latency | Độ trễ bổ sung do expansion và hợp nhất |

Một thử nghiệm cơ bản so sánh hai cấu hình:

1. Baseline: chỉ dùng query gốc.
2. Expansion: query gốc cộng các candidate đã qua lọc.

Giữ nguyên embedding model, vector store, filter, `topK` và bộ dữ liệu. So sánh recall, precision, nguồn độc lập, chất lượng câu trả lời, token và latency. Nếu recall tăng nhưng precision giảm mạnh hoặc context bị chiếm bởi nguồn lặp, cần điều chỉnh candidate generation và deduplication.

Drift có thể xuất hiện khi prompt sinh query thay đổi, model đổi phiên bản, tài liệu thêm thuật ngữ mới hoặc cách người dùng đặt câu hỏi thay đổi. Theo dõi tỷ lệ candidate bị loại theo lý do, tỷ lệ thay đổi thực thể và chất lượng retrieval theo thời gian. Khi cập nhật model/prompt, chạy lại tập kiểm tra trước khi triển khai rộng.

## 13. Những lỗi thường gặp

- **Sinh quá nhiều biến thể:** tăng chi phí và latency mà không tăng nguồn hữu ích.
- **Chỉ loại trùng chuỗi:** bỏ sót các câu khác chữ nhưng cùng ý nghĩa.
- **Khử trùng lặp chỉ bằng embedding similarity:** có thể loại nhầm biến thể dùng thuật ngữ khác có ích.
- **Không giữ query gốc:** mất điểm tham chiếu để so sánh và fallback.
- **Không kiểm tra phủ định và điều kiện:** candidate có thể đảo mục tiêu hoặc mốc thời gian.
- **Cho LLM tự mở rộng phạm vi:** query có thể chuyển từ hủy gia hạn sang hoàn tiền, xóa tài khoản hoặc hành động khác.
- **Hợp nhất score không cùng thang đo:** kết quả xếp hạng có thể sai khi cộng trực tiếp score từ các query khác nhau.
- **Không khử trùng lặp tài liệu sau retrieval:** cùng chunk xuất hiện nhiều lần và chiếm top-k.
- **Filter do candidate điều khiển:** có nguy cơ vượt quyền hoặc truy xuất dữ liệu tenant khác.
- **Chỉ đo recall:** bỏ qua precision, chất lượng câu trả lời, chi phí và độ trễ.

## 14. Quy trình áp dụng trong Spring AI RAG

Khi thêm query expansion vào pipeline, hãy thực hiện theo trình tự:

1. Giữ nguyên query gốc và xác định intent contract gồm hành động, đối tượng, mục tiêu, phủ định, thực thể và điều kiện.
2. Sinh một số candidate giới hạn, yêu cầu chỉ thay đổi cách diễn đạt hoặc thuật ngữ có căn cứ.
3. Chuẩn hóa và loại các bản sao chính xác.
4. Kiểm tra candidate có giữ nguyên ID, ngày, số, phủ định và ràng buộc nghiệp vụ không.
5. Đánh giá intent alignment; loại candidate thêm giả định hoặc chuyển sang mục tiêu khác.
6. Khử trùng lặp ngữ nghĩa nhưng giữ các biến thể bổ sung từ vựng có giá trị.
7. Giới hạn số query, concurrency, token và thời gian xử lý.
8. Chạy retrieval với cùng filter được tạo từ security context đã xác thực.
9. Hợp nhất kết quả theo chunk ID, vị trí và thứ hạng; giữ metadata về query đã tìm thấy nguồn.
10. Đánh giá recall, precision, intent preservation, unique source coverage, cost và latency so với baseline.
11. Theo dõi drift và kiểm tra lại khi đổi model, prompt, chunking hoặc dữ liệu.

Query expansion chỉ có ích khi các biến thể mở rộng cách tìm mà vẫn giữ nguyên điều người dùng muốn biết. Loại truy vấn trùng giúp tiết kiệm tài nguyên; loại truy vấn sai lệch giúp tránh đưa bằng chứng không liên quan vào context. Giữ query gốc, bảo toàn các ràng buộc và đánh giá trên dữ liệu thực là nền tảng để mở rộng truy vấn an toàn trong ứng dụng Spring AI RAG.

## 15. Tự kiểm tra

1. Truy vấn trùng ngữ nghĩa khác truy vấn sai lệch ý định như thế nào?
2. Vì sao cần tạo intent contract trước khi sinh candidate query?
3. Những thành phần nào của câu hỏi cần được giữ nguyên trong mọi biến thể?
4. Vì sao không nên chỉ dùng embedding similarity để loại truy vấn gần giống nhau?
5. Khi hợp nhất kết quả từ nhiều query, vì sao RRF thường an toàn hơn cộng trực tiếp score chưa chuẩn hóa?
6. Làm thế nào để bảo đảm query expansion không thay đổi tenant hoặc phạm vi quyền truy cập?
7. Những chỉ số nào cần so sánh giữa retrieval chỉ dùng query gốc và retrieval có expansion?
