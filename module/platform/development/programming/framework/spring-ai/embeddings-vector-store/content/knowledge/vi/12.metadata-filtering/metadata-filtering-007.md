# Phân biệt lọc trước với lọc sau tìm kiếm và ảnh hưởng đến số kết quả

Tìm kiếm vector xếp hạng tài liệu theo mức gần nhau giữa embedding của câu hỏi và embedding đã lưu. Trong ứng dụng thực tế, không phải mọi tài liệu trong kho đều được phép hoặc phù hợp để tham gia một truy vấn. Hệ thống có thể cần giới hạn theo tenant, loại tài liệu, ngôn ngữ, trạng thái hiệu lực hoặc thời gian cập nhật. Vị trí áp dụng điều kiện lọc ảnh hưởng trực tiếp đến tập ứng viên, số kết quả trả về, độ trễ và khả năng bảo vệ dữ liệu.

Hai cách xử lý thường được nhắc đến là **lọc trước tìm kiếm (pre-filter)** và **lọc sau tìm kiếm (post-filter)**. Lọc trước giới hạn tập tài liệu đủ điều kiện trước khi chọn các vector gần nhất. Lọc sau lấy một tập ứng viên gần nhất trước, rồi mới loại những tài liệu không thỏa điều kiện. Nếu lọc sau chỉ nhận một số lượng ứng viên nhỏ, kết quả cuối cùng có thể ít hơn topK dù trong kho vẫn còn nhiều tài liệu phù hợp với bộ lọc.

Trong Spring AI, SearchRequest có thể mang filterExpression để chuyển điều kiện lọc xuống VectorStore. Tuy nhiên, cách backend thực thi điều kiện đó phụ thuộc từng vector store và loại chỉ mục. Cần phân biệt ý nghĩa logic của điều kiện lọc với cách bộ máy tìm kiếm thực sự duyệt chỉ mục vector.

## 1. Bài toán lọc trong tìm kiếm tương đồng

Giả sử kho tri thức của một ứng dụng có 10.000 chunk từ nhiều khách hàng. Một người dùng thuộc tenant A hỏi: “Điều kiện hoàn tiền là gì?”. Kho có 1.000 chunk của tenant A, 4.000 chunk của tenant B và phần còn lại thuộc các tenant khác.

Ứng dụng cần tìm các đoạn gần nghĩa với câu hỏi trong phạm vi tenant A. Nếu tìm kiếm vector trên toàn bộ kho trước rồi mới loại các kết quả không thuộc tenant A, một số vị trí đầu có thể bị chiếm bởi tài liệu của tenant khác. Khi đó, ứng dụng nhận được ít kết quả hơn số lượng yêu cầu, mặc dù tenant A có nhiều tài liệu.

Điều kiện lọc có thể phục vụ nhiều mục đích:

- **Phân tách tenant:** chỉ truy xuất dữ liệu thuộc tenant của người dùng đã xác thực.
- **Phân loại nội dung:** chỉ tìm trong chính sách, hướng dẫn, FAQ hoặc tài liệu kỹ thuật.
- **Ngôn ngữ:** giới hạn tài liệu theo ngôn ngữ phù hợp với truy vấn.
- **Trạng thái:** chỉ tìm tài liệu đang hiệu lực hoặc đã được phê duyệt.
- **Thời gian:** giới hạn theo khoảng thời gian hoặc phiên bản nghiệp vụ.
- **Phạm vi quyền:** chỉ đưa vào tìm kiếm tài liệu mà người dùng có quyền xem.

Điều kiện lọc phải xuất phát từ yêu cầu nghiệp vụ và ngữ cảnh đáng tin cậy. Với tenant và quyền truy cập, ứng dụng phải xác định điều kiện ở phía máy chủ dựa trên danh tính đã xác thực.

## 2. Lọc trước tìm kiếm (pre-filter)

Lọc trước giới hạn tập dữ liệu đủ điều kiện trước khi chọn các vector gần nhất. Có thể hình dung quy trình:

1. Áp dụng điều kiện metadata để xác định tập tài liệu được phép tham gia.
2. Tìm các vector gần câu hỏi nhất trong tập đủ điều kiện.
3. Xếp hạng và trả về tối đa topK kết quả, đồng thời áp dụng các điều kiện khác như ngưỡng tương đồng.

Ví dụ, nếu truy vấn chỉ được phép tìm trong tenant A, tập ứng viên của phép tìm kiếm được giới hạn vào các tài liệu có tenantId bằng tenant-a. Các vector thuộc tenant khác không cạnh tranh vị trí trong danh sách kết quả.

### 2.1. Đặc điểm của pre-filter

- Kết quả gần nhất được chọn trong phạm vi đã lọc.
- Nếu tập đủ điều kiện có ít nhất topK tài liệu phù hợp với truy vấn và backend tìm được chúng, hệ thống có thể trả đủ topK.
- Nếu bộ lọc quá hẹp hoặc không có tài liệu phù hợp, số kết quả vẫn có thể thấp hơn topK hoặc bằng không.
- Điều kiện lọc được thực thi trong backend có thể giảm lượng dữ liệu phải chuyển về ứng dụng.
- Với truy vấn phân quyền, lọc tại backend giúp giới hạn dữ liệu tham gia truy xuất và giảm nguy cơ để nội dung ngoài phạm vi xuất hiện trong tầng ứng dụng.

Pre-filter không tự động bảo đảm tìm kiếm chính xác hoặc đủ kết quả. Với chỉ mục vector gần đúng (ANN), backend có thể duyệt một số ứng viên từ chỉ mục rồi áp dụng điều kiện metadata trong quá trình tìm kiếm. Nếu chỉ mục hoặc cấu hình không duyệt đủ ứng viên, kết quả vẫn có thể ít hơn topK. Cần kiểm tra cách backend kết hợp lọc với chỉ mục.

## 3. Lọc sau tìm kiếm (post-filter)

Lọc sau lấy một tập các vector gần nhất từ kho trước, sau đó mới áp dụng điều kiện metadata:

1. Tìm candidateK vector gần câu hỏi nhất trên tập dữ liệu mà truy vấn ban đầu nhìn thấy.
2. Nhận các tài liệu ứng viên.
3. Loại tài liệu không thỏa điều kiện metadata.
4. Trả về tối đa topK tài liệu còn lại.

Ví dụ, ứng dụng lấy 5 kết quả gần nhất trên toàn bộ kho rồi lọc tenant A. Nếu trong 5 kết quả chỉ có một tài liệu thuộc tenant A, danh sách cuối cùng chỉ còn một tài liệu. Kho có thể vẫn chứa hàng trăm tài liệu phù hợp của tenant A, nhưng chúng không nằm trong 5 ứng viên ban đầu nên không được xem xét.

### 3.1. Đặc điểm của post-filter

- Có thể dễ triển khai ở tầng ứng dụng khi backend không hỗ trợ bộ lọc cần thiết.
- Có thể dùng như bước kiểm tra bổ sung sau khi backend truy xuất.
- Số kết quả sau lọc thường thấp hơn hoặc bằng số ứng viên ban đầu.
- Có nguy cơ bỏ lỡ tài liệu phù hợp nằm ngoài tập ứng viên đã lấy.
- Có thể cần lấy nhiều ứng viên hơn, làm tăng chi phí truy vấn, dữ liệu truyền về và thời gian xử lý.

Post-filter không nên là ranh giới phân quyền chính. Nếu backend đã trả tài liệu ngoài tenant vào tiến trình ứng dụng rồi mới lọc, nội dung đó đã đi qua một tầng xử lý có thể ghi log, đo đạc hoặc xử lý nhầm. Với dữ liệu cần cách ly, hãy đẩy điều kiện quyền truy cập xuống backend và xác minh backend thực sự áp dụng điều kiện đó trong truy vấn.

## 4. So sánh pre-filter và post-filter

| Tiêu chí | Pre-filter | Post-filter |
|---|---|---|
| Thời điểm lọc | Giới hạn tập đủ điều kiện trước khi chọn kết quả gần nhất | Lọc sau khi đã lấy một tập ứng viên gần nhất |
| Tập được xếp hạng | Các tài liệu thỏa điều kiện lọc | Tập ứng viên ban đầu, có thể chứa tài liệu không thỏa điều kiện |
| Số kết quả | Có thể đạt topK nếu đủ tài liệu phù hợp và backend tìm được chúng | Không vượt số ứng viên đã lấy; thường có thể thiếu topK |
| Khả năng bỏ lỡ tài liệu phù hợp | Phụ thuộc cách backend kết hợp filter và chỉ mục | Cao hơn khi tài liệu phù hợp nằm ngoài tập ứng viên ban đầu |
| Chi phí | Có thể giảm dữ liệu ứng viên; hiệu năng phụ thuộc backend và độ chọn lọc | Có thể tăng số ứng viên phải lấy và xử lý |
| Phân quyền | Phù hợp hơn khi backend thực thi filter đáng tin cậy | Không nên dùng làm cơ chế phân quyền duy nhất |
| Cách triển khai | Filter expression hoặc điều kiện truy vấn của vector store | Lấy kết quả rồi lọc trong ứng dụng hoặc tầng truy vấn ngoài |

Khác biệt cốt lõi là tập tài liệu nào được tham gia vào bước chọn các vector gần nhất. Với pre-filter, thứ hạng được xác định trong tập đã lọc. Với post-filter, ứng dụng chỉ giữ lại những tài liệu thỏa điều kiện trong danh sách đã được xếp hạng trước đó.

## 5. Ảnh hưởng đến số lượng kết quả

Giả sử người dùng yêu cầu topK bằng 5. Trong toàn bộ kho, 20% tài liệu thuộc tenant đang truy vấn.

Nếu post-filter lấy đúng 5 ứng viên gần nhất toàn cục, số tài liệu thuộc tenant có thể rất ít. Với giả định minh họa rằng phân bố tenant trong các ứng viên gần giống tỷ lệ toàn kho, số kết quả còn lại trung bình chỉ khoảng:

\[
5 \times 20\% = 1
\]

Đây chỉ là phép ước lượng trực quan. Các tài liệu gần câu hỏi có thể tập trung ở một tenant cụ thể, nên kết quả thực tế không nhất thiết tuân theo tỷ lệ toàn kho.

Với pre-filter, hệ thống chọn 5 tài liệu gần nhất trong tập tenant đã giới hạn. Nếu tập đó có đủ tài liệu và backend tìm được các ứng viên phù hợp, kết quả có thể đạt đủ 5.

### 5.1. Ví dụ số lượng

| Bước | Post-filter | Pre-filter |
|---|---:|---:|
| Số tài liệu trong kho | 10.000 | 10.000 |
| Tài liệu thỏa filter tenant A | 2.000 | 2.000 |
| Số ứng viên lấy trước/sau lọc | 5 ứng viên toàn kho | Tìm trong 2.000 tài liệu đủ điều kiện |
| Ứng viên thuộc tenant A | 1 | Không áp dụng |
| Kết quả cuối | 1 | Tối đa 5 |

Nếu post-filter lấy trước 50 ứng viên, có thể thu được nhiều hơn 1 tài liệu tenant A. Tuy nhiên, không có bảo đảm 50 ứng viên sẽ chứa đủ 5 tài liệu phù hợp. Khi bộ lọc có độ chọn lọc cao, cần tăng lượng ứng viên hoặc dùng cách lọc trong backend.

### 5.2. Công thức ước lượng khi lấy dư ứng viên

Gọi:

- K là số kết quả ứng dụng mong muốn.
- C là số ứng viên lấy trước khi post-filter.
- s là tỷ lệ tài liệu thỏa bộ lọc trong tập ứng viên.

Theo một giả định phân bố đơn giản, số kết quả còn lại kỳ vọng xấp xỉ:

\[
E[\text{results}] \approx C \times s
\]

Để có kỳ vọng ít nhất K kết quả, có thể ước lượng:

\[
C \approx \frac{K}{s}
\]

Ví dụ, cần 5 kết quả và ước lượng chỉ 10% ứng viên thỏa filter thì có thể bắt đầu thử lấy khoảng 50 ứng viên. Đây không phải bảo đảm thống kê cho từng truy vấn. Tỷ lệ thỏa filter trong nhóm vector gần câu hỏi có thể khác tỷ lệ toàn kho; phải đo trên dữ liệu thực tế.

Lấy dư ứng viên giúp giảm tình trạng thiếu kết quả, nhưng không khắc phục triệt để giới hạn của post-filter. Nó có thể làm tăng độ trễ, chi phí truyền dữ liệu và bộ nhớ. Nếu candidateK vượt giới hạn backend hoặc ứng dụng, cần thiết kế truy vấn khác thay vì tiếp tục tăng số lượng.

## 6. Dùng filterExpression trong Spring AI

Spring AI cho phép truyền điều kiện metadata qua SearchRequest. Ví dụ tìm tối đa 5 tài liệu trong tenant A và nhóm chính sách:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Điều kiện để được hoàn tiền là gì?")
    .topK(5)
    .filterExpression(
        "tenantId == 'tenant-a' && documentType == 'policy'"
    )
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Trong trường hợp backend hỗ trợ filter expression, điều kiện được chuyển tới vector store để thực thi cùng truy vấn. Đây là cách ưu tiên khi cần giới hạn tập dữ liệu ngay tại kho.

Một số lưu ý:

- Cú pháp filter expression và toán tử được hỗ trợ phụ thuộc phiên bản Spring AI và vector store.
- Kiểu dữ liệu metadata phải khớp với cách biểu thức so sánh.
- Giá trị tenant phải lấy từ ngữ cảnh bảo mật phía máy chủ.
- Không nối trực tiếp chuỗi filter từ input người dùng; xây dựng biểu thức từ các trường đã xác thực và escape theo parser của backend.
- Kiểm tra backend có thực sự áp dụng filter trong quá trình tìm kiếm hay chỉ lọc các ứng viên đã duyệt.

Nếu backend không hỗ trợ biểu thức hoặc không hỗ trợ kiểu lọc cần thiết, cần chọn adapter, truy vấn native hoặc chiến lược khác có thể kiểm soát được. Không giả định mọi implementation VectorStore có cùng mức hỗ trợ metadata.

## 7. Minh họa post-filter ở tầng ứng dụng

Post-filter có thể được viết bằng cách lấy một số ứng viên lớn hơn topK, sau đó lọc metadata trong Java:

~~~java
import java.util.List;
import java.util.Objects;

public List<Document> searchWithPostFilter(
        String question,
        String authorizedTenantId,
        int requestedK,
        int candidateK) {

    SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(candidateK)
        .build();

    List<Document> candidates =
        vectorStore.similaritySearch(request);

    return candidates.stream()
        .filter(document -> Objects.equals(
            document.getMetadata().get("tenantId"),
            authorizedTenantId
        ))
        .limit(requestedK)
        .toList();
}
~~~

Đây là ví dụ để minh họa ảnh hưởng của post-filter. authorizedTenantId phải được lấy từ security context hoặc dịch vụ phân quyền đáng tin cậy. Không dùng giá trị tenant do client gửi trực tiếp. Trong hệ thống đa tenant có dữ liệu nhạy cảm, không dùng cách này thay cho filter phía backend.

Nếu chỉ lấy candidateK bằng requestedK, danh sách sau lọc thường thiếu kết quả khi một phần ứng viên thuộc tenant khác. Tăng candidateK có thể cải thiện số lượng nhưng không bảo đảm đủ kết quả và có thể làm tăng chi phí.

Ngoài ra, ví dụ giả định metadata có trường tenantId kiểu chuỗi. Nếu dữ liệu lưu kiểu khác, cần chuẩn hóa và so sánh đúng kiểu. Nếu metadata có thể null, cần kiểm tra an toàn trước khi truy cập.

## 8. Điều kiện lọc trong truy vấn PostgreSQL/PGvector

Với PGvector, điều kiện metadata có thể được biểu diễn trong câu truy vấn SQL cùng phép đo khoảng cách vector. Ví dụ khái quát dùng toán tử cosine distance <=>:

~~~sql
SELECT id, content, metadata
FROM vector_store
WHERE metadata ->> 'tenantId' = :tenant_id
ORDER BY embedding <=> CAST(:query_vector AS vector)
LIMIT :top_k;
~~~

Về mặt logic SQL, WHERE giới hạn các hàng đủ điều kiện trước khi ORDER BY và LIMIT xác định kết quả. Đây là dạng truy vấn có ngữ nghĩa pre-filter.

Tên bảng, cột embedding, cột metadata và cách bind vector phải khớp schema thực tế của ứng dụng. Ví dụ này mô tả ý tưởng truy vấn; không phải tên bảng cố định của mọi cấu hình PGvectorStore.

### 8.1. Chú ý khi dùng chỉ mục ANN

Ngữ nghĩa của câu SQL không đồng nghĩa với việc chỉ mục vector luôn duyệt toàn bộ tập đã lọc trước khi tìm gần nhất. Với chỉ mục gần đúng như HNSW hoặc IVFFlat, backend có thể duyệt các ứng viên từ chỉ mục rồi áp dụng điều kiện metadata trong quá trình hoặc sau bước duyệt. Khi bộ lọc có độ chọn lọc cao, số hàng còn lại có thể thấp hơn LIMIT.

PGvector có các tùy chọn và cơ chế iterative index scan ở những phiên bản hỗ trợ, cho phép tiếp tục duyệt thêm ứng viên khi điều kiện lọc làm số kết quả chưa đủ. Cấu hình và hành vi phụ thuộc phiên bản extension, loại chỉ mục và tham số tìm kiếm. Cần đọc tài liệu đúng phiên bản, đo trên dữ liệu thực và kiểm tra số kết quả thực nhận.

Vì vậy, khi đánh giá pre-filter với PGvector, cần xem cả:

- Câu SQL có đặt điều kiện metadata trong truy vấn hay không.
- PostgreSQL chọn kế hoạch thực thi nào.
- Chỉ mục vector là exact scan hay approximate scan.
- Số ứng viên được duyệt và số hàng còn lại sau filter.
- Cấu hình iterative scan hoặc tham số tìm kiếm có áp dụng không.
- Độ trễ, mức sử dụng tài nguyên và recall trên tập đánh giá.

Không nên kết luận rằng chỉ cần có WHERE là mọi truy vấn ANN sẽ luôn trả đủ topK tài liệu thỏa filter.

## 9. Lọc trước, lọc sau và độ chính xác tìm kiếm gần đúng

Pre-filter và post-filter là hai khái niệm về thứ tự logic. Khi có ANN index, cách backend thực hiện vật lý có thể phức tạp hơn:

1. **Exact search trên tập đã lọc:** backend xét các vector thuộc tập đủ điều kiện và xếp hạng chính xác theo phép đo đã chọn. Nếu đủ dữ liệu, đây là cơ sở rõ ràng để nhận topK trong tập lọc.
2. **ANN với filter tích hợp:** backend duyệt chỉ mục gần đúng và kết hợp điều kiện metadata. Tùy cách triển khai, bộ lọc có thể khiến chỉ một phần ứng viên được giữ lại.
3. **ANN rồi post-filter:** backend lấy một số ứng viên gần nhất trước, sau đó loại những ứng viên không thỏa điều kiện.
4. **Iterative filtering/scan:** backend tiếp tục duyệt thêm ứng viên cho tới khi đạt số lượng hoặc chạm giới hạn cấu hình.

Một hệ thống có thể nhận filter expression ở API nhưng vẫn dùng cơ chế ANN có hành vi gần với post-filter ở tầng chỉ mục. Do đó, cần phân biệt:

- **Filter semantics:** tài liệu nào được phép xuất hiện trong kết quả cuối.
- **Execution strategy:** backend áp dụng filter và duyệt vector index theo thứ tự nào.

Filter semantics phải được bảo đảm cho mọi truy vấn. Execution strategy cần được đánh giá để kiểm soát recall, số kết quả và hiệu năng.

## 10. Bộ lọc có độ chọn lọc cao và thấp

Độ chọn lọc (selectivity) mô tả tỷ lệ tài liệu thỏa điều kiện trong tập dữ liệu. Một filter chọn lọc cao chỉ giữ lại một phần nhỏ kho; filter chọn lọc thấp giữ lại phần lớn kho.

| Ví dụ filter | Đặc điểm | Tác động cần xem xét |
|---|---|---|
| language = 'vi' khi phần lớn kho là tiếng Việt | Selectivity thấp | Có thể ít ảnh hưởng số ứng viên |
| documentType = 'policy' trong kho có nhiều loại tài liệu | Selectivity trung bình | Cần đo số ứng viên còn lại |
| tenantId = 'tenant-a' khi tenant A có ít dữ liệu | Selectivity cao | Post-filter dễ thiếu kết quả; ANN có thể cần duyệt thêm |
| status = 'active' khi phần lớn tài liệu đã hết hiệu lực | Selectivity cao | Cần kiểm tra số lượng bản ghi còn đủ để trả topK |
| Kết hợp tenant, ngôn ngữ, loại và trạng thái | Có thể rất cao | Cần đánh giá filter kết hợp và index hỗ trợ |

Một filter đơn lẻ có thể có selectivity thấp nhưng tổ hợp nhiều điều kiện lại rất cao. Không nên ước lượng dựa trên từng trường riêng biệt; cần đo số bản ghi thỏa tổ hợp điều kiện thực tế.

## 11. Kết hợp filter với similarityThreshold và topK

Số kết quả cuối cùng thường chịu ảnh hưởng đồng thời của:

- Tập tài liệu thỏa filter.
- Số ứng viên backend duyệt được.
- Giới hạn topK.
- Ngưỡng similarityThreshold.
- Cách backend triển khai exact search hoặc ANN.

Ví dụ, topK bằng 5 và similarityThreshold bằng 0.75 không bảo đảm có 5 kết quả. Nếu chỉ có 3 tài liệu thỏa filter và vượt ngưỡng, kết quả tối đa là 3. Nếu ANN chỉ tìm được 2 ứng viên đủ điều kiện, kết quả có thể còn 2 dù kho có nhiều tài liệu liên quan hơn.

Khi kết quả ít hơn mong đợi, kiểm tra theo thứ tự:

1. Có đủ bản ghi thỏa filter không?
2. Filter có đúng kiểu và giá trị metadata không?
3. Ngưỡng tương đồng có quá cao không?
4. topK có bị giới hạn bởi backend không?
5. ANN index có duyệt đủ ứng viên sau khi lọc không?
6. Dữ liệu đã ingest đầy đủ và thuộc phiên bản hiện hành chưa?

Không tự động bỏ filter phân quyền hoặc hạ ngưỡng đến mức đưa tài liệu ngoài phạm vi vào kết quả chỉ để đạt số lượng yêu cầu.

## 12. Kiểm tra số lượng và chất lượng kết quả

Nên xây dựng tập truy vấn kiểm thử có nhãn, bao gồm các trường hợp filter rộng, filter hẹp, filter kết hợp và không có dữ liệu phù hợp. Với mỗi truy vấn, ghi nhận:

- requestedTopK: số kết quả ứng dụng yêu cầu.
- candidateCount: số ứng viên backend hoặc bước tìm kiếm đầu tiên trả về, nếu quan sát được.
- eligibleCount: số ứng viên còn lại sau filter.
- returnedCount: số kết quả cuối.
- filterSelectivity: tỷ lệ bản ghi thỏa filter trong kho hoặc tập ứng viên.
- latency: thời gian truy vấn.
- recallAtK và precisionAtK: chất lượng tìm kiếm trên tập có nhãn.

Một số phép so sánh hữu ích:

| Thử nghiệm | Mục đích |
|---|---|
| Exact search với filter trên tập nhỏ | Tạo kết quả tham chiếu trong tập đủ điều kiện |
| ANN với filter | Đo tốc độ và mức độ gần với kết quả tham chiếu |
| ANN với post-filter và candidateK tăng dần | Đo mức thiếu kết quả và chi phí lấy dư |
| Filter rộng so với filter hẹp | Xem tác động của selectivity |
| Filter đơn so với filter kết hợp | Phát hiện điều kiện kết hợp làm giảm số kết quả |
| Cùng truy vấn với threshold khác nhau | Phân biệt thiếu ứng viên do filter và do ngưỡng |

Nếu backend không cung cấp candidateCount hoặc số ứng viên đã duyệt, ghi nhận những số liệu ứng dụng có thể quan sát và dùng công cụ quản trị hoặc kế hoạch truy vấn của backend để phân tích sâu hơn. Không suy đoán số ứng viên nội bộ từ số kết quả cuối.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Lấy topK nhỏ rồi mới lọc tenant | Kết quả cuối thiếu dù kho có dữ liệu phù hợp | Đưa filter xuống backend hoặc tăng candidateK có đo lường |
| Coi filterExpression luôn là pre-filter vật lý | Có thể đánh giá sai hành vi ANN | Kiểm tra execution strategy và index của backend |
| Dùng post-filter làm cơ chế phân quyền | Nội dung ngoài phạm vi có thể đi vào tầng ứng dụng | Áp dụng filter quyền ở backend và kiểm tra lại trước khi trả |
| Chỉ tăng candidateK mà không đo | Tăng độ trễ và chi phí nhưng vẫn có thể thiếu | Đo selectivity và hiệu quả từng mức candidateK |
| Dùng metadata sai kiểu | Filter không khớp hoặc backend báo lỗi | Chuẩn hóa kiểu dữ liệu khi ingest |
| Bỏ qua threshold khi phân tích thiếu kết quả | Nhầm lẫn giữa lọc metadata và lọc tương đồng | Kiểm tra từng điều kiện riêng |
| Không kiểm tra filter kết hợp | Tổ hợp điều kiện có thể loại gần hết dữ liệu | Đo số bản ghi thỏa toàn bộ predicate |
| Tin rằng SQL WHERE bảo đảm ANN trả đủ topK | Bỏ qua cách index duyệt và lọc ứng viên | Kiểm tra phiên bản, index và iterative scan |

## 14. Quy trình chọn và kiểm tra chiến lược lọc

Luồng quyết định có thể tổ chức như sau:

~~~mermaid
flowchart TD
    A["Nhận truy vấn và ngữ cảnh quyền"] --> B["Xây dựng metadata predicate ở server"]
    B --> C{"Backend hỗ trợ filter trong truy vấn?"}
    C -->|Có| D["Truyền filterExpression tới VectorStore"]
    C -->|Không| E["Đánh giá adapter hoặc backend khác"]
    D --> F["Kiểm tra cách index thực thi filter"]
    F --> G{"Số kết quả và recall đạt yêu cầu?"}
    G -->|Có| H["Trả kết quả đã kiểm tra phạm vi"]
    G -->|Không| I["Điều chỉnh ANN scan, candidate hoặc chiến lược lọc"]
    I --> F
    E --> J["Nếu post-filter, lấy dư ứng viên có giới hạn"]
    J --> K["Lọc tại server và đo số kết quả còn lại"]
    K --> L["Kiểm tra quyền trước khi trả"]
    L --> H
~~~

Khi chọn chiến lược:

1. Xác định filter nào là điều kiện phân quyền và filter nào chỉ phục vụ chất lượng tìm kiếm.
2. Ưu tiên thực thi điều kiện phân quyền trong backend.
3. Xác minh backend dùng exact search, ANN, filter tích hợp hay post-filter ở tầng index.
4. Đo selectivity của filter đơn và filter kết hợp.
5. Thử nhiều giá trị topK, threshold và cấu hình tìm kiếm.
6. Nếu cần post-filter, chọn candidateK có giới hạn và đo tỷ lệ đủ kết quả.
7. Kiểm tra nội dung, tenant và phiên bản của mọi kết quả trước khi đưa vào RAG.

## 15. Nguyên tắc áp dụng với Spring AI VectorStore

Khi phân biệt lọc trước và lọc sau tìm kiếm, hãy ghi nhớ:

1. Pre-filter giới hạn tập tài liệu đủ điều kiện trước khi chọn các vector gần nhất.
2. Post-filter loại tài liệu sau khi đã lấy một tập ứng viên; số kết quả cuối có thể thấp hơn topK.
3. Lấy dư ứng viên có thể giảm thiếu kết quả nhưng làm tăng chi phí và không bảo đảm đủ topK.
4. Dùng SearchRequest.filterExpression khi backend hỗ trợ, nhưng xác minh cách implementation thực thi filter.
5. Không đồng nhất điều kiện WHERE về mặt logic với việc ANN index luôn lọc trước khi duyệt ứng viên.
6. Đo ảnh hưởng của selectivity, topK, threshold, loại chỉ mục và cấu hình iterative scan.
7. Xây dựng điều kiện tenant và quyền truy cập từ ngữ cảnh tin cậy ở phía máy chủ.
8. Không dùng post-filter ở tầng ứng dụng làm ranh giới bảo mật duy nhất.
9. Kiểm tra cả số lượng, chất lượng, độ trễ và phạm vi quyền của kết quả.

Trong Spring AI, VectorStore và SearchRequest tạo giao diện thống nhất để truyền truy vấn cùng điều kiện metadata. Tuy nhiên, hiệu quả và thứ tự thực thi filter phụ thuộc backend. Hiểu rõ pre-filter, post-filter và cách chỉ mục gần đúng xử lý điều kiện lọc giúp ứng dụng trả đủ kết quả phù hợp, kiểm soát chi phí và bảo vệ đúng phạm vi dữ liệu.
