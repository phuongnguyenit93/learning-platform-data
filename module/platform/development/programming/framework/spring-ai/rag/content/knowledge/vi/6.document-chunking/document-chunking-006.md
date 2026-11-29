# Thiết kế đoạn chồng lấn và đánh đổi trùng lặp ngữ cảnh

Khi chia tài liệu thành các chunk để xây dựng hệ thống Retrieval-Augmented Generation (RAG), ranh giới giữa hai chunk có thể làm mất mối liên hệ giữa các câu. Ví dụ, một chunk kết thúc bằng điều kiện “trừ các trường hợp sau”, còn danh sách ngoại lệ nằm ở đầu chunk kế tiếp. Nếu truy xuất chỉ lấy chunk đầu, mô hình có thể hiểu thiếu điều kiện. **Overlap** (đoạn chồng lấn) giải quyết một phần vấn đề bằng cách lặp lại một phần nội dung ở cuối chunk trước tại đầu chunk sau.

Overlap giúp giữ ngữ cảnh quanh ranh giới, nhưng cũng tạo dữ liệu trùng lặp. Khi tăng overlap, ứng dụng phải embedding và lưu nhiều token hơn; khi truy xuất, nhiều chunk gần giống nhau có thể cùng chiếm các vị trí `topK`, làm giảm độ đa dạng của ngữ cảnh. Vì vậy, mục tiêu không phải là tạo overlap càng lớn càng tốt, mà là chọn mức lặp đủ để giữ ý nghĩa ở ranh giới với chi phí và mức trùng lặp có thể chấp nhận.

Trong **SPRING_AI_RAG**, tài liệu được nạp, chia chunk, tạo embedding và lưu vào `VectorStore`; các chunk được truy xuất sẽ trở thành ngữ cảnh cho `ChatClient` hoặc thành phần tạo câu trả lời tương ứng. Thiết kế overlap cần xét tokenizer của embedding model, ngân sách context của chat model, cấu trúc tài liệu, metadata nguồn và chất lượng câu trả lời có dẫn chứng. Bài này trình bày cách chọn overlap, tính chi phí, tránh lặp kết quả và đánh giá bằng dữ liệu thực tế.

## 1. Overlap là gì?

Giả sử một đoạn văn bản được chia thành các chunk có kích thước tối đa 500 token. Nếu chunk tiếp theo bắt đầu trước vị trí kết thúc của chunk trước 80 token, thì 80 token cuối của chunk trước được lặp lại ở đầu chunk sau. Đó là overlap 80 token.

```text
Văn bản gốc:  [------------------------------------------------------------]

Chunk 1:      [--------------------]
Chunk 2:                   [--------------------]
                            <--- overlap --->
Chunk 3:                                      [--------------------]
```

Với cách chia đều, có thể định nghĩa:

- (C): kích thước tối đa của một chunk, tính bằng token.
- (O): số token chồng lấn giữa hai chunk liền kề.
- (S): bước dịch vị trí bắt đầu của chunk kế tiếp (stride).

Quan hệ cơ bản:

\[
S = C - O
\]

Ví dụ, chunk tối đa 500 token và overlap 80 token thì mỗi chunk tiếp theo bắt đầu sau chunk trước 420 token. Các chunk có thể được biểu diễn như sau:

| Chunk | Khoảng token trong tài liệu gốc | Nội dung lặp với chunk trước |
|---|---:|---:|
| 1 | 0–499 | Không có |
| 2 | 420–919 | 420–499 (80 token) |
| 3 | 840–1.339 | 840–919 (80 token) |

Đây là mô hình minh họa theo token và kích thước cố định. Splitter thực tế có thể điều chỉnh ranh giới để giữ câu, đoạn, heading hoặc dấu phân cách; khi đó số token thực tế mỗi chunk và overlap có thể không đúng tuyệt đối với con số cấu hình.

## 2. Vì sao cần overlap?

Một chunk được truy xuất độc lập cần chứa đủ ngữ cảnh để người đọc hiểu nội dung. Nếu ranh giới cắt qua quan hệ giữa hai câu, hai đoạn hoặc một quy tắc và ngoại lệ, chunk riêng lẻ có thể trở nên mơ hồ.

### Giữ quan hệ giữa các câu liền kề

Ví dụ, tài liệu có nội dung:

```text
Người dùng phải bật xác thực đa yếu tố trước khi truy cập bảng điều khiển.
Yêu cầu này không áp dụng cho tài khoản dịch vụ đã được cấp chứng thư riêng
và được quản lý bởi nền tảng định danh tập trung.
```

Nếu chunk đầu kết thúc sau câu thứ nhất, còn chunk sau chỉ chứa câu thứ hai, việc truy xuất một trong hai chunk có thể không đủ để diễn giải quy tắc. Overlap giúp chunk sau có lại câu trước, còn chunk trước có thể chứa một phần đầu của câu tiếp theo nếu cách chia và kích thước cho phép.

### Giữ điều kiện, ngoại lệ và tham chiếu

Các tài liệu chính sách thường dùng cấu trúc “điều kiện”, “trừ trường hợp”, “trừ khi”, “theo mục X” hoặc “các bước sau”. Nếu phần giải thích và phần ngoại lệ bị tách rời, câu trả lời có thể bỏ qua giới hạn quan trọng. Overlap làm giảm nguy cơ mất mối liên hệ ngay tại ranh giới.

### Giúp truy xuất khi câu hỏi nhắm vào phần giao nhau

Người dùng có thể hỏi về một câu nằm ở cuối mục trước và cần câu mở đầu của mục kế tiếp để hiểu ý nghĩa. Khi nội dung đó xuất hiện trong cả hai chunk, khả năng một kết quả đơn lẻ chứa đủ ngữ cảnh có thể tăng lên.

Overlap đặc biệt hữu ích khi dữ liệu nguồn là văn xuôi dài, parser không giữ được cấu trúc mục một cách hoàn hảo hoặc câu hỏi thường dựa vào quan hệ giữa các câu liền kề. Nếu tài liệu có heading và ranh giới đoạn rõ, việc chia theo cấu trúc có thể giảm nhu cầu overlap lớn.

## 3. Đánh đổi: overlap làm tăng dung lượng và chi phí

Mỗi token bị lặp lại vẫn phải được gửi qua bước embedding và được lưu trong vector store như một phần của chunk khác. Do đó, overlap làm tăng tổng lượng token cần xử lý và số vector cần quản lý.

Với tài liệu dài (L) token, chunk kích thước (C) và overlap (O), stride là (C-O). Khi bỏ qua ảnh hưởng của chunk cuối và các ranh giới được điều chỉnh, số chunk xấp xỉ:

\[
N \approx \left\lceil \frac{L}{C-O} \right\rceil
\]

Tổng số token được đưa vào các chunk xấp xỉ (N \times C). Với tài liệu đủ dài, hệ số tăng dữ liệu so với cách chia không overlap có thể ước lượng:

\[
F \approx \frac{C}{C-O}
\]

Phần overhead tương đối xấp xỉ:

\[
Overhead \approx \frac{O}{C-O}
\]

Ví dụ với chunk 500 token và overlap 100 token:

- Stride là 400 token.
- Hệ số lượng token xử lý xấp xỉ (500/400 = 1,25).
- Overhead xấp xỉ 25% so với cách chia không overlap trên tài liệu dài.

| Chunk tối đa (C) | Overlap (O) | Stride (S) | Hệ số token xấp xỉ | Overhead xấp xỉ |
|---:|---:|---:|---:|---:|
| 500 | 0 | 500 | 1,00× | 0% |
| 500 | 50 | 450 | 1,11× | 11,1% |
| 500 | 100 | 400 | 1,25× | 25% |
| 500 | 150 | 350 | 1,43× | 42,9% |
| 500 | 250 | 250 | 2,00× | 100% |

Đây là ước lượng cho cách chia đều. Chi phí thực tế còn phụ thuộc cách splitter giữ ranh giới, kích thước tài liệu, số chunk cuối, giá embedding, metadata và backend. Nếu tài liệu được nạp lại nhiều lần hoặc có nhiều phiên bản, overhead do overlap có thể cộng dồn đáng kể.

## 4. Overlap ảnh hưởng đến retrieval và top-k như thế nào?

Overlap có thể tăng khả năng một chunk chứa đủ ngữ cảnh, nhưng cũng làm các chunk liền kề giống nhau. Khi người dùng đặt câu hỏi, vector search có thể trả về nhiều chunk gần như trùng lặp từ cùng một tài liệu.

Ví dụ, `topK=5` có thể trả về:

| Vị trí | Chunk | Nội dung |
|---:|---|---|
| 1 | `policy#chunk-08` | Điều kiện hoàn tiền và phần mở đầu ngoại lệ |
| 2 | `policy#chunk-09` | Phần cuối chunk 08 lặp lại và phần tiếp theo |
| 3 | `policy#chunk-07` | Một phần nội dung gần với chunk 08 |
| 4 | `faq#chunk-03` | Câu trả lời liên quan từ FAQ |
| 5 | `guide#chunk-12` | Hướng dẫn bổ sung |

Ba trong năm vị trí đầu có thể dành cho cùng một đoạn nội dung. Mô hình nhận nhiều token lặp nhưng không có thêm ba phần bằng chứng độc lập. Điều này làm giảm độ đa dạng nguồn, tăng chi phí prompt và có thể đẩy một tài liệu khác có thông tin quan trọng ra khỏi top-k.

Các dấu hiệu cần theo dõi:

- Nhiều kết quả liên tiếp có cùng `source_id` và chỉ số chunk gần nhau.
- Nội dung giữa các kết quả có tỷ lệ trùng lặp cao.
- Tăng overlap nhưng recall nguồn liên quan không cải thiện tương ứng.
- Prompt chứa nhiều đoạn lặp, trong khi các nguồn khác không được đưa vào.
- Số token context tăng nhanh hơn mức cải thiện chất lượng câu trả lời.

Có thể giảm hiện tượng này bằng cách điều chỉnh overlap, tăng tính cấu trúc của chunk, khử trùng lặp kết quả hoặc giới hạn số chunk tối đa từ cùng một tài liệu. Tuy nhiên, không nên loại bỏ mọi chunk cùng nguồn: một câu hỏi có thể cần nhiều phần khác nhau của cùng một tài liệu. Cần khử trùng lặp dựa trên nội dung và khoảng vị trí, không chỉ dựa vào `source_id`.

## 5. Chọn overlap theo loại tài liệu

Overlap nên được quyết định theo rủi ro mất ngữ cảnh ở ranh giới và cách người dùng đặt câu hỏi. Không nên áp dụng cùng một giá trị cho mọi loại nội dung.

| Loại tài liệu | Cách chia ưu tiên | Cân nhắc overlap |
|---|---|---|
| Chính sách và quy trình | Giữ nguyên mục, điều kiện, ngoại lệ và danh sách | Có thể dùng overlap nhỏ giữa các đoạn liền kề nếu quan hệ câu cần được giữ |
| Tài liệu hướng dẫn kỹ thuật | Chia theo heading, bước thực hiện và ví dụ | Giữ phần dẫn giải hoặc điều kiện trước/sau bước |
| FAQ | Giữ câu hỏi cùng câu trả lời thành một đơn vị | Thường không cần overlap lớn giữa hai cặp FAQ độc lập |
| Mã nguồn | Chia theo class, method hoặc khối logic | Giữ chữ ký, tên class hoặc phần chú thích cần thiết; tránh cắt giữa cấu trúc cú pháp |
| Bảng | Giữ header, đơn vị và các hàng liên quan | Lặp header cho nhóm hàng tiếp theo có thể hữu ích hơn overlap theo số token thuần túy |
| Văn bản OCR | Chia theo đoạn sau khi làm sạch lỗi nhận dạng | Overlap nhỏ có thể giảm tác động khi ranh giới đoạn bị sai |
| Tài liệu đa ngôn ngữ | Giữ ranh giới câu và mục theo từng ngôn ngữ | Đo token theo tokenizer thực tế; không suy overlap từ số ký tự |

Với bảng, cách lặp lại tiêu đề cột ở mỗi chunk có thể hữu ích hơn việc lặp một số token cuối của chunk trước. Với mã nguồn, giữ nguyên một method hoặc cấu trúc cú pháp có thể tốt hơn việc cắt cơ học. Với FAQ, một cặp hỏi-đáp hoàn chỉnh thường là đơn vị retrieval tự nhiên; overlap giữa các FAQ độc lập có thể làm tăng nhiễu.

## 6. Chọn kích thước chunk và overlap cùng nhau

Overlap không thể được chọn độc lập với kích thước chunk. Nếu chunk quá nhỏ, một overlap 100 token có thể chiếm phần lớn nội dung hữu ích. Nếu chunk rất lớn, overlap 100 token có thể chỉ là phần nhỏ và không đủ giữ quan hệ cần thiết. Hãy xét cả tỷ lệ overlap trên chunk:

\[
r = \frac{O}{C}
\]

Tỷ lệ này giúp so sánh các cấu hình có kích thước chunk khác nhau, nhưng không phải tiêu chí chất lượng duy nhất. Hai cấu hình cùng tỷ lệ có thể cho kết quả khác vì cấu trúc tài liệu và ranh giới ngữ nghĩa khác nhau.

Một quy trình chọn cấu hình thực tế:

1. Chọn kích thước chunk ban đầu theo giới hạn embedding model và cấu trúc tài liệu.
2. Tạo baseline với overlap bằng 0 hoặc mức rất nhỏ.
3. Thử một vài mức overlap tăng dần, chẳng hạn 5%, 10% và 20% kích thước chunk, nếu phù hợp với loại dữ liệu.
4. Đo số chunk, token ingest, dung lượng lưu trữ và tỷ lệ chunk trùng lặp.
5. Chạy bộ câu hỏi chuẩn để đo recall, độ chính xác top-k, độ đa dạng nguồn và chất lượng câu trả lời.
6. So sánh độ trễ và chi phí generation với mức cải thiện chất lượng.
7. Chọn cấu hình đạt yêu cầu nghiệp vụ với chi phí và độ trùng lặp chấp nhận được.

Các tỷ lệ trong bước thử nghiệm chỉ là các điểm bắt đầu để so sánh, không phải quy tắc chung. Với một kho tài liệu có cấu trúc tốt, baseline không overlap có thể đã đủ. Với văn bản dài, nhiều tham chiếu và parser khó giữ ranh giới, mức overlap cao hơn có thể đáng thử.

## 7. Kết hợp overlap với ranh giới ngữ nghĩa

Chia theo token cố định có ưu điểm dễ kiểm soát kích thước, nhưng có thể cắt giữa câu hoặc giữa một mục. Chia theo cấu trúc giữ được ý nghĩa nhưng một mục dài có thể vượt giới hạn model. Một chiến lược thường hiệu quả là kết hợp cả hai:

1. Tách tài liệu theo cấu trúc lớn như heading, section, đoạn, hàng bảng hoặc method.
2. Gộp các đơn vị nhỏ liền kề cho đến khi gần kích thước chunk mục tiêu.
3. Nếu một đơn vị vượt giới hạn, tách tiếp theo câu hoặc đoạn nhỏ hơn.
4. Áp dụng overlap ở ranh giới còn có nguy cơ mất quan hệ ngữ nghĩa.
5. Kiểm tra lại token count bằng tokenizer phù hợp với embedding model.

```mermaid
flowchart TD
    A[Tài liệu đã chuẩn hóa] --> B[Tách theo heading và cấu trúc]
    B --> C{Đơn vị nằm trong giới hạn token?}
    C -->|Có| D[Gộp các đơn vị liên quan]
    C -->|Không| E[Tách theo câu hoặc đoạn]
    D --> F[Đánh giá ranh giới ngữ nghĩa]
    E --> F
    F --> G[Thêm overlap có chọn lọc]
    G --> H[Đếm token và kiểm tra metadata]
    H --> I[Embedding và lưu VectorStore]
```

Overlap có chọn lọc nghĩa là chỉ lặp lại nội dung khi ranh giới có nguy cơ làm mất quan hệ cần thiết. Ví dụ, giữ một câu định nghĩa ở đầu chunk tiếp theo, lặp header bảng hoặc giữ tiêu đề mục cùng phần đầu nội dung. Cách này có thể giảm token lặp so với việc áp dụng một overlap cố định cho mọi ranh giới.

## 8. Triển khai trong Spring AI

Spring AI cung cấp các thành phần đọc tài liệu, chia nhỏ và lưu `Document` vào `VectorStore`. `TokenTextSplitter` có thể hỗ trợ chia theo kích thước token, nhưng API và khả năng cấu hình overlap cụ thể cần được xác minh theo phiên bản Spring AI đang dùng. Không nên giả định rằng mọi phiên bản `TokenTextSplitter` đều có tham số overlap hoặc dùng tokenizer chính xác của provider.

Nếu splitter có sẵn không đáp ứng chính sách overlap, có thể xây dựng một thành phần chia chunk tùy chỉnh hoặc bước transform riêng. Ví dụ dưới đây mô tả chính sách ở cấp ứng dụng; `TokenCounter` và `TokenSlicer` là abstraction do ứng dụng định nghĩa, không phải API có sẵn của Spring AI:

```java
record ChunkingPolicy(int maxTokens, int overlapTokens) {
    ChunkingPolicy {
        if (maxTokens <= 0) {
            throw new IllegalArgumentException("maxTokens must be positive");
        }
        if (overlapTokens < 0 || overlapTokens >= maxTokens) {
            throw new IllegalArgumentException(
                "overlapTokens must be >= 0 and < maxTokens"
            );
        }
    }

    int stride() {
        return maxTokens - overlapTokens;
    }
}

interface TokenCounter {
    int count(String text);
}

interface TokenSlicer {
    String slice(String text, int startToken, int endToken);
}
```

Thuật toán chia theo cửa sổ token có thể được mô tả như sau:

```text
tokens = tokenize(documentText)
start = 0

while start < tokens.length:
    end = min(start + maxTokens, tokens.length)
    chunk = tokens[start:end]
    emit(chunk)

    if end == tokens.length:
        break

    start = end - overlapTokens
```

Trong triển khai thật, cần xử lý thêm ranh giới câu/đoạn, văn bản rỗng, chunk cuối quá ngắn, metadata và khả năng tokenizer giải mã token thành văn bản. Không nên tự cắt chuỗi Java theo chỉ số ký tự rồi gọi đó là token overlap. Nếu dùng tokenizer theo byte pair hoặc vocabulary riêng, cần thao tác trên token ID hoặc thư viện tokenizer tương ứng.

Khi tạo `Document` cho từng chunk, giữ metadata nguồn và vị trí gốc để truy vết:

```java
Map<String, Object> metadata = Map.of(
    "source_id", sourceId,
    "chunk_index", chunkIndex,
    "start_token", startToken,
    "end_token", endToken,
    "overlap_tokens", overlapTokens,
    "section", sectionTitle
);

Document chunk = Document.builder()
    .id(sourceId + "#chunk-" + chunkIndex)
    .text(chunkText)
    .metadata(metadata)
    .build();
```

Các trường `start_token` và `end_token` có ý nghĩa theo tokenizer được dùng để chia chunk. Nếu tokenizer thay đổi, các offset cũ không nhất thiết còn tương ứng. Nên lưu tên/phiên bản tokenizer hoặc `chunking_version` trong metadata hay manifest của lần ingest để có thể tái tạo.

Đối với dữ liệu nhiều tenant, metadata như `tenant_id`, `classification`, `source_id` và phiên bản tài liệu phải được kế thừa đúng trên mọi chunk. Overlap không được làm thay đổi phạm vi quyền; chunk lặp lại vẫn thuộc cùng tài liệu và phải áp dụng cùng điều kiện truy xuất.

## 9. Giảm trùng lặp sau retrieval

Ngay cả khi cần overlap trong ingest, không nhất thiết phải gửi tất cả chunk tương tự vào prompt. Có thể thêm một bước hậu xử lý sau vector search để tăng độ đa dạng của ngữ cảnh.

Một số chiến lược:

- **Deduplication theo nội dung:** chuẩn hóa văn bản và loại bỏ kết quả giống hệt hoặc gần như giống nhau.
- **Deduplication theo vị trí:** nếu hai chunk cùng `source_id` và vùng token giao nhau quá lớn, chỉ giữ một chunk hoặc hợp nhất phần nội dung cần thiết.
- **Giới hạn theo tài liệu:** đặt số chunk tối đa từ một `source_id`, nhưng cho phép tăng giới hạn khi câu hỏi cần nhiều mục trong cùng tài liệu.
- **Merge chunk liền kề:** khi hai chunk liên tiếp cùng nguồn và có vùng giao nhau, ghép chúng thành một đoạn có cấu trúc trước khi đưa vào prompt, sau đó kiểm tra lại token budget.
- **Reranking và diversity:** xếp hạng lại theo mức liên quan và khuyến khích kết quả có nội dung hoặc nguồn đa dạng.

Ví dụ logic đơn giản:

```text
results = vectorSearch(query, candidateK)
ranked = rerank(query, results)
selected = []

for candidate in ranked:
    if overlapsTooMuchWithSelected(candidate):
        continue
    if sourceLimitReached(candidate.sourceId):
        continue
    selected.add(candidate)
    if selected.size == finalK:
        break
```

Đây là pseudocode mô tả chính sách hậu xử lý, không phải API Spring AI cụ thể. Cần định nghĩa ngưỡng trùng lặp theo loại nội dung. Với FAQ hoặc các đoạn ngắn, hai chunk có thể giống nhau nhưng vẫn mang câu trả lời khác nhau; deduplication quá mạnh có thể loại bỏ bằng chứng hữu ích. Với các chunk overlap liền kề từ cùng một văn bản, so sánh offset gốc thường đáng tin cậy hơn chỉ so sánh embedding similarity.

## 10. Đánh giá cấu hình overlap

Không thể kết luận overlap tốt hơn chỉ từ số lượng chunk hoặc cảm nhận khi đọc một vài ví dụ. Hãy xây dựng tập câu hỏi có đáp án và nguồn chuẩn, sau đó so sánh các cấu hình trên cùng tập dữ liệu.

Các chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa | Điều cần quan sát |
|---|---|---|
| Recall@k | Tỷ lệ câu hỏi có nguồn chuẩn xuất hiện trong top-k | Overlap có giúp tìm thấy đoạn hỗ trợ không? |
| Precision@k | Tỷ lệ kết quả top-k thực sự liên quan | Có tăng chunk nhiễu hoặc chunk lặp không? |
| Context diversity | Mức đa dạng nội dung hoặc nguồn trong context | Top-k có bị chiếm bởi chunk liền kề không? |
| Duplicate ratio | Tỷ lệ nội dung lặp giữa các chunk được chọn | Overlap có tạo nhiều kết quả gần trùng nhau không? |
| Answer faithfulness | Mức độ câu trả lời được hỗ trợ bởi nguồn | Có bỏ sót điều kiện hoặc ngoại lệ ở ranh giới không? |
| Citation coverage | Tỷ lệ phát biểu quan trọng có nguồn hỗ trợ | Nguồn được dẫn có đủ và đúng không? |
| Tokens per request | Token context trung bình và p95 | Chi phí prompt tăng bao nhiêu? |
| Latency | Độ trễ retrieval và generation | Hậu xử lý/dedup có làm tăng thời gian không? |

Thiết kế thử nghiệm nên giữ nguyên embedding model, vector store, prompt, `topK` và tập câu hỏi; chỉ thay đổi chunk size hoặc overlap theo từng lượt. Nếu thay nhiều yếu tố cùng lúc, sẽ khó xác định yếu tố nào tạo ra cải thiện.

Ví dụ một ma trận thử nghiệm:

| Cấu hình | Chunk size | Overlap | Mục tiêu |
|---|---:|---:|---|
| A | 500 token | 0 | Baseline |
| B | 500 token | 50 | Overlap nhỏ |
| C | 500 token | 100 | Overlap trung bình |
| D | 500 token | 150 | Kiểm tra lợi ích và chi phí khi lặp nhiều hơn |

Các giá trị trên chỉ là ví dụ để thiết kế thí nghiệm, không phải cấu hình khuyến nghị mặc định. Cần chọn kích thước phù hợp với embedding model và loại tài liệu thực tế. Khi so sánh, báo cáo cả chất lượng, token ingest, số vector, context token, chi phí và độ trễ.

## 11. Những lỗi thường gặp

- **Đặt overlap quá lớn:** stride nhỏ làm số chunk và lượng token tăng nhanh; các kết quả truy xuất có thể gần trùng nhau.
- **Đặt overlap bằng số ký tự thay vì token:** không phản ánh giới hạn của embedding model và tokenizer.
- **Áp dụng cùng overlap cho mọi loại tài liệu:** FAQ, bảng, mã nguồn và văn xuôi có ranh giới ngữ nghĩa khác nhau.
- **Không giữ metadata vị trí:** khó xác định hai chunk có thực sự chồng lấn trên văn bản gốc hay không.
- **Để top-k bị chiếm bởi cùng một tài liệu:** context mất tính đa dạng và có thể bỏ qua nguồn độc lập.
- **Khử trùng lặp quá mạnh:** có thể loại bỏ các phần nội dung khác nhau nhưng cùng nguồn.
- **Không tính overlap vào chi phí ingest:** dự toán embedding và dung lượng vector store thấp hơn thực tế.
- **Không đánh giá câu trả lời:** cải thiện Recall@k chưa chắc cải thiện độ đúng hoặc khả năng dẫn nguồn.
- **Thay đổi chiến lược chunking nhưng giữ vector cũ:** dữ liệu trong vector store không còn phản ánh cấu hình mới; cần re-index có kiểm soát.

## 12. Quy trình áp dụng trong dự án Spring AI RAG

Khi thiết kế overlap cho một kho tri thức, hãy thực hiện lần lượt:

1. Xác định embedding model, tokenizer, giới hạn đầu vào và kích thước chunk mục tiêu.
2. Phân loại tài liệu theo cấu trúc và cách người dùng truy vấn.
3. Tạo baseline chia theo cấu trúc với overlap bằng 0 hoặc mức nhỏ.
4. Chọn các mức overlap thử nghiệm theo token, bảo đảm (0 \le O < C).
5. Lưu `source_id`, `chunk_index`, offset, phiên bản chunking và metadata phân quyền cho từng chunk.
6. Đo số chunk, token ingest, dung lượng lưu trữ và tỷ lệ trùng lặp.
7. Chạy retrieval evaluation với câu hỏi có nguồn chuẩn, bao gồm câu hỏi cần thông tin nằm qua ranh giới chunk.
8. Kiểm tra top-k có bị chiếm bởi các chunk liền kề; thử deduplication hoặc merge khi cần.
9. Đánh giá câu trả lời, dẫn nguồn, token context, độ trễ và chi phí.
10. Chốt cấu hình theo loại tài liệu, ghi version và re-index có kiểm soát khi thay đổi.

Overlap là một công cụ để giảm mất ngữ cảnh tại ranh giới chunk. Khi được chọn có căn cứ, nó giúp đoạn được truy xuất giữ đủ điều kiện và phần giải thích cần thiết. Khi dùng quá mức, nó làm tăng token, dung lượng, số vector và kết quả lặp. Một thiết kế tốt kết hợp ranh giới ngữ nghĩa, overlap vừa đủ, metadata vị trí và bước kiểm soát độ đa dạng sau retrieval.

## 13. Tự kiểm tra

1. Nếu chunk size là 500 token và overlap là 100 token, stride của cách chia cửa sổ cố định bằng bao nhiêu?
2. Vì sao overlap có thể giúp giữ ngữ cảnh nhưng đồng thời làm giảm độ đa dạng của top-k?
3. Với bảng dữ liệu, vì sao lặp header có thể hữu ích hơn việc lặp một số token cuối của chunk trước?
4. Những metadata nào giúp xác định hai chunk có chồng lấn trên cùng tài liệu gốc?
5. Ngoài Recall@k, cần đo những chỉ số nào để đánh giá đánh đổi giữa chất lượng và chi phí?
6. Vì sao không nên giả định mọi phiên bản `TokenTextSplitter` đều hỗ trợ cấu hình overlap?
