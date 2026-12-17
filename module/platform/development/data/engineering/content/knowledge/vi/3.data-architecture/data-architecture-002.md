# So sánh data warehouse, data lake và lakehouse theo nhu cầu

Một tổ chức muốn tổng hợp doanh số có thể cần những bảng phân tích nhất quán, truy vấn SQL nhanh và nhiều người dùng BI cùng truy cập. Một nhóm khác cần giữ ảnh, nhật ký và sự kiện để xây mô hình. Một nhóm nữa muốn nhiều công cụ xử lý dùng chung dữ liệu dạng bảng trên nền lưu trữ tệp. Các nhu cầu này tạo ra những trọng tâm thiết kế khác nhau.

Data warehouse, data lake và lakehouse là ba cách tiếp cận kiến trúc thường gặp trong Data Engineering. Chúng không phải ba nấc nâng cấp mà mọi nền tảng phải đi qua. Phương án phù hợp cần được đánh giá theo dữ liệu, người dùng, tải truy vấn, cập nhật, độ tin cậy, quản trị và năng lực vận hành. Các pipeline theo lô hoặc thời gian thực, phép biến đổi với dbt hay Spark, kiểm tra chất lượng, lineage và thực hành DataOps vẫn cần được thiết kế trong cả ba cách tiếp cận.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Giải thích mục tiêu và thành phần điển hình của warehouse, lake và lakehouse.
- Phân biệt lớp lưu trữ, định dạng tệp, định dạng bảng, catalog và engine xử lý.
- So sánh các cách tiếp cận theo nhu cầu sử dụng thay vì chỉ theo tên công nghệ.
- Nhận diện các khả năng phải kiểm chứng như giao dịch, cập nhật, đọc đồng thời và phục hồi.
- Đề xuất một kiến trúc đơn giản phù hợp, bao gồm trường hợp kết hợp nhiều lớp.
- Xây tiêu chí thử nghiệm trước khi quyết định triển khai hoặc chuyển đổi.

## 2. Bắt đầu từ lớp lưu trữ đến giao diện sử dụng

Một nền tảng phân tích có nhiều lớp. Nếu gộp tất cả vào một tên gọi, rất dễ suy ra những khả năng mà hệ thống thực tế chưa có.

| Lớp | Vai trò | Câu hỏi cần đặt |
|---|---|---|
| Lưu trữ vật lý | Giữ byte dữ liệu trên đĩa, lưu trữ đối tượng hoặc hệ thống khác | Độ bền, chi phí, khả năng truy cập và giới hạn là gì? |
| Định dạng tệp | Mã hóa bản ghi hoặc cột trong từng tệp | Hỗ trợ kiểu dữ liệu, nén và đọc chọn lọc ra sao? |
| Cách quản lý bảng | Xác định tập tệp thuộc một bảng và các phiên bản thay đổi | Cập nhật, commit, snapshot và ghi đồng thời được quản lý thế nào? |
| Catalog và metadata | Định danh bảng, schema, vị trí và thông tin quản lý liên quan | Ai tra cứu, cập nhật và kiểm soát các đối tượng này? |
| Engine | Thực hiện đọc, ghi và tính toán | Hỗ trợ phép toán, tối ưu và đồng thời ở mức nào? |
| Lớp phục vụ và ngữ nghĩa | Cung cấp giao diện, mô hình và định nghĩa chỉ số | Người dùng truy vấn dữ liệu nào và hiểu theo nghĩa gì? |
| Kiểm soát xuyên suốt | Quyền, chất lượng, lineage, giám sát và vận hành | Ai chịu trách nhiệm và bằng chứng được ghi ở đâu? |

Một thư mục chứa tệp cột chưa tự trở thành hệ thống có giao dịch bảng. Có catalog chưa có nghĩa mọi engine đều thực thi cùng một chính sách truy cập. Một engine truy vấn SQL trên tệp chưa tự cung cấp mọi chức năng của một kho dữ liệu được quản lý.

Các lớp có thể được một nền tảng đóng gói cùng nhau hoặc do nhiều thành phần phối hợp. Kiến trúc phải nêu rõ ai thực hiện từng trách nhiệm.

## 3. Data warehouse: tập trung vào dữ liệu phân tích được quản lý

### 3.1. Trọng tâm

**Data warehouse — kho dữ liệu** là môi trường tổ chức và phục vụ dữ liệu cho phân tích. Nó thường cung cấp bảng, schema, SQL, cơ chế quản lý dữ liệu và những khả năng tối ưu truy vấn trong một giao diện tương đối thống nhất.

Một luồng điển hình là:

```mermaid
flowchart LR
    A[Nguồn vận hành] --> B[Thu thập]
    B --> C[Lớp tiếp nhận]
    C --> D[Mô hình phân tích trong warehouse]
    D --> E[BI và phân tích SQL]
```

Mục tiêu chính là cung cấp dữ liệu có nghĩa rõ, phù hợp truy vấn và được vận hành như một dịch vụ phân tích. Mô hình chiều, bảng tổng hợp hoặc các mô hình phân tích khác có thể được sử dụng tùy nhu cầu.

### 3.2. Khi nào đáng xem xét?

Warehouse thường là điểm khởi đầu hợp lý khi:

- Dữ liệu dùng chủ yếu dưới dạng bảng và người dùng làm việc nhiều bằng SQL hoặc BI.
- Cần nhiều truy vấn đồng thời với mức đáp ứng ổn định.
- Nhóm muốn một giao diện quản lý bảng và phục vụ phân tích tập trung.
- Khối lượng và kiểu biến đổi phù hợp với nền tảng đã chọn.
- Cần giảm phần công việc tự tích hợp giữa lưu trữ, bảng và engine.

Một warehouse vẫn có thể hỗ trợ dữ liệu bán cấu trúc, dữ liệu bên ngoài hoặc tách lưu trữ và tính toán. Những khả năng này phụ thuộc hệ thống cụ thể. Không nên định nghĩa warehouse chỉ bằng mô hình phần cứng hoặc giới hạn của một thế hệ công nghệ.

### 3.3. Những điều cần kiểm chứng

- Tải truy vấn đồng thời và cơ chế phân bổ tài nguyên.
- Chi phí nạp, biến đổi, truy vấn, lưu trữ và sao chép dữ liệu.
- Khả năng xử lý cập nhật, xóa và lịch sử theo yêu cầu.
- Khả năng truy xuất dữ liệu bằng các công cụ ngoài giao diện chính.
- Giới hạn với tệp lớn, dữ liệu nhị phân hoặc những kiểu tính toán đặc thù.
- Mức phụ thuộc vào cú pháp, tính năng và giao diện của nền tảng.

Một warehouse không tự tạo ra định nghĩa doanh thu đúng. Nhóm vẫn cần thống nhất mức chi tiết, đơn vị, quy tắc thời gian, kiểm tra và chủ sở hữu.

## 4. Data lake: nền lưu trữ linh hoạt cho nhiều dạng dữ liệu

### 4.1. Trọng tâm

**Data lake — hồ dữ liệu** là cách tổ chức lưu trữ nhiều dạng dữ liệu, thường trên nền tệp hoặc lưu trữ đối tượng, để các engine khác nhau có thể xử lý. Nó có thể chứa dữ liệu nguồn, dữ liệu đã chuẩn hóa, tệp cột, văn bản, ảnh hoặc các dạng khác.

```mermaid
flowchart LR
    A[Bảng, sự kiện, tệp, ảnh] --> B[Thu thập]
    B --> C[Lake với các vùng dữ liệu được quản lý]
    C --> D[Xử lý phân tán]
    C --> E[Khám phá và khoa học dữ liệu]
    C --> F[Truy vấn SQL qua engine phù hợp]
```

Tính linh hoạt giúp giữ và sử dụng nhiều dạng dữ liệu, nhưng cũng tạo trách nhiệm quản lý. Cần biết dữ liệu nằm đâu, có nghĩa gì, ai được dùng và phiên bản nào phù hợp.

### 4.2. Khi nào đáng xem xét?

Lake thường đáng xem xét khi:

- Cần lưu giữ nhiều dạng dữ liệu để xử lý hoặc khám phá về sau.
- Cần dùng các engine hoặc thư viện chuyên biệt cho những bài toán khác nhau.
- Lịch sử lớn và nhu cầu đọc không giống nhau giữa các nhóm.
- Dữ liệu nguồn cần được lưu trong thời hạn phù hợp để truy vết hoặc tái xử lý.
- Các trường hợp sử dụng chưa hoàn toàn được mô hình hóa trước khi thu thập.

“Có thể giữ dữ liệu linh hoạt” không có nghĩa được thu thập mọi trường vô thời hạn. Quyền sử dụng, phân loại và lưu giữ vẫn là ràng buộc.

### 4.3. Không chỉ là một nơi chứa tệp

Nếu không có định danh, catalog, tài liệu, quyền và kiểm soát vòng đời, lake dễ trở thành nơi có nhiều dữ liệu nhưng khó dùng. Người dùng có thể không biết tệp nào hoàn chỉnh, schema nào đúng hoặc dữ liệu có được phép sử dụng không.

Ngay cả khi chỉ lưu dữ liệu gốc, nhóm vẫn cần quy tắc tên, metadata nguồn, phạm vi nạp, trạng thái hoàn tất và chính sách lưu giữ. Các vùng đã chuẩn hóa hoặc phục vụ phân tích cần thêm kiểm tra và ngữ nghĩa rõ ràng.

### 4.4. Những điều cần kiểm chứng

- Cách công bố một tập dữ liệu hoàn chỉnh khi gồm nhiều tệp.
- Cách tránh người đọc nhìn thấy trạng thái ghi dở.
- Quản lý schema và thay đổi lịch sử.
- Khả năng cập nhật hoặc xóa mà không phải xử lý lại phạm vi quá lớn.
- Cách tránh quá nhiều tệp nhỏ và phân vùng không phù hợp.
- Hiệu năng truy vấn, mức đồng thời và chi phí trên engine được chọn.
- Chính sách truy cập có được thực thi nhất quán qua mọi đường đọc không.

Không phải data lake nào cũng thiếu giao dịch hoặc quản trị. Những khả năng này có thể được bổ sung qua các lớp quản lý. Cần phân tích cấu hình thực tế thay vì gán một giới hạn tuyệt đối theo tên gọi.

## 5. Lakehouse: quản lý bảng và phân tích trên nền lake

### 5.1. Trọng tâm

**Lakehouse** là cách tiếp cận kết hợp nền lưu trữ của lake với các khả năng quản lý bảng và phân tích thường gắn với warehouse. Mục tiêu thường là cho phép dữ liệu dạng bảng trên nền lake được cập nhật, đọc nhất quán và phục vụ nhiều kiểu xử lý trong một kiến trúc có quản lý.

Một cấu trúc khái quát:

```mermaid
flowchart LR
    A[Nguồn dữ liệu] --> B[Thu thập]
    B --> C[Lưu trữ nền lake]
    C --> D[Lớp bảng và metadata]
    D --> E[Engine SQL]
    D --> F[Engine xử lý và ML]
    E --> G[BI và ứng dụng phân tích]
    H[Catalog, quyền, chất lượng và lineage] -.-> D
    H -.-> E
    H -.-> F
```

Một lớp quản lý bảng thường theo dõi tập tệp của bảng, snapshot hoặc phiên bản metadata và cơ chế commit. Từ đó hệ thống có thể cung cấp những khả năng như đọc nhất quán, cập nhật hoặc lịch sử, tùy định dạng bảng, engine, catalog và nền tảng.

### 5.2. Định dạng tệp khác định dạng bảng

Một tệp cột cho phép lưu và đọc dữ liệu hiệu quả trong từng tệp. Khi một bảng có hàng nghìn tệp và nhiều tiến trình cùng thay đổi, cần thêm cách xác định phiên bản bảng và tập tệp nào đang có hiệu lực.

Lớp bảng có thể giúp giải quyết việc đó, nhưng mọi engine phải hỗ trợ đúng phiên bản giao thức và cách commit. Việc cùng đọc được một tệp không có nghĩa cùng hỗ trợ cập nhật, xóa hoặc schema evolution trên một bảng.

Nếu một tiến trình ghi tệp ngoài cơ chế quản lý bảng, dữ liệu đó có thể không xuất hiện trong snapshot hoặc phá vỡ kỳ vọng của các thành phần khác. Giao diện ghi được hỗ trợ phải là một phần của thiết kế.

### 5.3. Khi nào đáng xem xét?

Lakehouse đáng xem xét khi:

- Tổ chức muốn nhiều engine dùng chung dữ liệu dạng bảng trên nền lake.
- Cần kết hợp xử lý phân tán, SQL phân tích và khoa học dữ liệu trên các lớp có quản lý.
- Có nhu cầu cập nhật, xóa, lịch sử hoặc đọc nhất quán trên dữ liệu tệp.
- Cần giảm một số bản sao giữa các hệ thống nhưng vẫn đáp ứng tải sử dụng.
- Nhóm có khả năng vận hành hoặc lựa chọn được nền tảng quản lý các lớp cần thiết.

Giảm sao chép là mục tiêu có thể đạt trong một số phạm vi, không phải bảo đảm sẽ không cần bản sao nào. Cache, bảng tổng hợp, lớp phục vụ riêng, bản sao phục hồi hoặc dữ liệu dẫn xuất vẫn có thể cần thiết.

### 5.4. Những điều cần kiểm chứng

- Đọc và ghi đồng thời hoạt động ra sao trên đúng engine được dùng?
- Giao dịch có phạm vi một bảng hay nhiều bảng? Có áp dụng cho mọi kiểu thao tác không?
- Engine hỗ trợ phiên bản định dạng bảng và các tính năng nào?
- Chính sách quyền có được áp dụng qua mọi engine không?
- Ai chịu trách nhiệm gộp tệp, dọn phiên bản cũ và bảo trì metadata?
- Dữ liệu lịch sử còn truy cập được bao lâu sau các thao tác dọn dẹp?
- Tải BI đồng thời và độ trễ truy vấn có đáp ứng không?
- Quá trình nâng cấp có làm thay đổi khả năng tương thích không?

Một lakehouse có giao dịch không tự có giao dịch nhiều bảng trong mọi nền tảng. Một tính năng lịch sử không tự là bản sao lưu đầy đủ. Cần kiểm chứng đúng phạm vi và điều kiện phục hồi.

## 6. So sánh theo nhu cầu, không theo khẩu hiệu

| Tiêu chí | Data warehouse | Data lake | Lakehouse |
|---|---|---|---|
| Trọng tâm điển hình | Phục vụ dữ liệu phân tích được quản lý | Lưu và xử lý linh hoạt nhiều dạng dữ liệu | Quản lý bảng và phục vụ phân tích trên nền lake |
| Giao diện nổi bật | Bảng, SQL và công cụ phân tích | Tệp, đối tượng và engine truy cập | Bảng có quản lý qua một hoặc nhiều engine |
| Dạng dữ liệu | Mạnh ở dữ liệu phân tích dạng bảng; khả năng khác tùy hệ thống | Có thể giữ nhiều dạng tệp và dữ liệu | Tập trung quản lý lớp bảng; dữ liệu khác vẫn có thể nằm trong lake |
| Schema | Thường được quản lý qua giao diện bảng | Phụ thuộc lớp quản lý và quy trình | Do lớp bảng, catalog và engine phối hợp |
| Cập nhật và xóa | Thường là thao tác bảng được nền tảng hỗ trợ | Cần cơ chế cụ thể trên tập tệp hoặc bảng | Thường có qua lớp bảng và engine tương thích |
| Tải SQL/BI | Cần đo độ trễ và đồng thời trên nền tảng | Cần engine và tổ chức dữ liệu phù hợp | Cần đo engine phục vụ, tối ưu và đồng thời |
| Nhiều engine dùng chung | Phụ thuộc giao diện và quyền truy cập | Linh hoạt ở mức tệp nhưng cần thống nhất nghĩa | Mục tiêu quan trọng, vẫn cần kiểm tra tương thích |
| Bảo trì | Nhiều phần có thể do nền tảng đóng gói | Nhóm phải xác định rõ trách nhiệm tích hợp | Có thể do nhóm hoặc nền tảng quản lý; không tự biến mất |
| Chi phí | Xét cả tài nguyên, truy vấn, nạp và vận hành | Xét cả lưu trữ, engine, tích hợp và quản lý | Xét cả engine, bảng, catalog, bảo trì và vận hành |
| Quản trị | Cần cấu hình và quy trình thực thi | Cần thiết kế xuyên các đường truy cập | Cần thực thi nhất quán trên nhiều lớp và engine |

Các cột mô tả xu hướng kiến trúc. Các sản phẩm thực tế có vùng giao nhau và có thể bổ sung những khả năng tương tự nhau. Cần kiểm tra nền tảng cụ thể trước khi đưa ra cam kết.

### 6.1. Schema-on-write và schema-on-read không phải ranh giới tuyệt đối

Warehouse thường được liên hệ với schema-on-write: dữ liệu phải phù hợp cấu trúc khi đưa vào bảng. Lake thường được liên hệ với schema-on-read: người đọc áp dụng cấu trúc khi sử dụng dữ liệu.

Trong thực tế, một lake vẫn có thể kiểm tra schema khi nạp; warehouse có thể nhận dữ liệu bán cấu trúc rồi chuẩn hóa sau. Lakehouse thường áp dụng quản lý schema ở lớp bảng, nhưng lớp dữ liệu gốc trong cùng lake có thể giữ biểu diễn nguồn.

Câu hỏi thiết kế quan trọng là kiểm tra gì, tại đâu, ai chịu trách nhiệm và người dùng được phép dựa vào điều kiện nào. Không nên chọn kiến trúc chỉ từ một cặp thuật ngữ.

### 6.2. Cả ba đều cần chất lượng và ngữ nghĩa

Một bảng giao dịch có khóa trùng sẽ gây sai số dù được lưu trong warehouse hay lakehouse. Một cột không có đơn vị vẫn khó dùng dù nằm trong lake có catalog tốt. Định dạng bảng và engine không tự quyết định thế nào là doanh thu, đơn hợp lệ hay khách hàng hoạt động.

Data Engineer phải phối hợp với chủ sở hữu nghiệp vụ để định nghĩa, triển khai kiểm tra, lưu metadata và xử lý ngoại lệ. Công nghệ cung cấp cơ chế; quy tắc sử dụng vẫn phải được thiết kế.

## 7. Bốn nhu cầu khác nhau, bốn hướng cân nhắc

### 7.1. Phân tích kinh doanh chủ yếu bằng SQL

Một doanh nghiệp có dữ liệu bán hàng và khách hàng dạng bảng, phần lớn người dùng dùng BI. Nhu cầu chính là mô hình phân tích rõ ràng, nhiều truy vấn đồng thời và quy trình hỗ trợ ổn định.

Warehouse là ứng viên tự nhiên để thử. Nếu đã có nền tảng lakehouse vận hành tốt, engine SQL của nó cũng có thể là ứng viên. Quyết định nên dựa trên tải thực, chi phí toàn phần và năng lực đội ngũ; không cần xây một lake chỉ để có đủ các tên gọi.

### 7.2. Lưu ảnh và nhật ký cho nghiên cứu

Một nhóm cần ảnh, tệp văn bản và dữ liệu nhãn cho xử lý chuyên biệt. Nền lake thường phù hợp để tổ chức tệp, manifest và metadata. Các bảng về nhãn, đặc trưng hoặc thống kê có thể được phục vụ qua warehouse hoặc lớp bảng lakehouse.

Không cần ép mọi ảnh vào mô hình bảng phân tích chỉ để thống nhất một công cụ. Ngược lại, chỉ lưu tệp không đủ: cần định danh ổn định, phiên bản bộ dữ liệu, quyền và mối liên hệ giữa ảnh với nhãn.

### 7.3. Nhiều engine cùng xử lý dữ liệu bảng lớn

Một tổ chức đã có lake, dùng xử lý phân tán để biến đổi và muốn SQL cùng đọc các bảng đã chuẩn hóa. Họ cần cập nhật, xóa và snapshot nhất quán.

Lakehouse là hướng đáng thử. Cần chọn một cơ chế quản lý bảng được các engine liên quan hỗ trợ, thống nhất đường ghi và thực thi quyền. Phải đo tải SQL và bảo trì, thay vì mặc định dùng chung tệp là đủ.

### 7.4. Dữ liệu phục vụ phản ứng tức thời trong ứng dụng

Một ứng dụng cần truy xuất theo khóa với độ trễ rất thấp hoặc thực hiện giao dịch vận hành. Không nên mặc định một trong ba kiến trúc phân tích thay thế cơ sở dữ liệu phục vụ ứng dụng.

Pipeline có thể dùng warehouse hoặc lakehouse để phân tích và tính đặc trưng, rồi cung cấp một lớp phục vụ phù hợp cho ứng dụng. Cần xác định ranh giới đồng bộ và cách kiểm soát tính đúng giữa các lớp. Tên “thời gian thực” của đường nạp không bảo đảm truy vấn của ứng dụng đạt yêu cầu.

## 8. Kiến trúc kết hợp: hữu ích khi có lý do cụ thể

Một phương án thường gặp là giữ dữ liệu nguồn và dữ liệu đa dạng trong lake, sau đó cung cấp các bảng phân tích cho warehouse. Một phương án khác dùng lakehouse cho lớp chuẩn hóa rồi có lớp phục vụ riêng cho một nhóm tải.

```mermaid
flowchart LR
    A[Nguồn] --> B[Thu thập]
    B --> C[Lớp gốc trong lake]
    C --> D[Chuẩn hóa và kiểm tra]
    D --> E[Lớp phân tích được quản lý]
    E --> F[BI]
    D --> G[Xử lý chuyên biệt hoặc ML]
    E --> H[Lớp phục vụ ứng dụng nếu cần]
```

Lớp phân tích trong sơ đồ có thể là warehouse hoặc bảng lakehouse tùy lựa chọn. Sơ đồ không yêu cầu phải triển khai mọi nhánh.

### 8.1. Lợi ích và chi phí của việc tách lớp

Tách lớp có thể giúp mỗi loại tải dùng môi trường phù hợp và tránh ảnh hưởng lẫn nhau. Nhưng nó cũng tạo sao chép, độ trễ, điểm lỗi và công việc đối soát.

Cần xác định:

- Bản nào là nguồn tham chiếu cho mỗi sản phẩm dữ liệu?
- Lớp nào được phép ghi và ai chịu trách nhiệm đồng bộ?
- Cập nhật hoặc xóa được lan truyền theo cơ chế nào?
- Nếu một lớp chậm, người dùng nhìn thấy trạng thái gì?
- Có thể truy vết một chỉ số qua các lớp không?
- Khi thay đổi định nghĩa, lịch sử được tính lại ở đâu?

Một bản sao phục vụ có lý do rõ có thể hữu ích. Nhiều bản sao không có chủ sở hữu làm tăng rủi ro khác biệt số liệu.

### 8.2. Các lớp raw, cleaned và curated không quyết định kiến trúc

Những tên như raw/bronze, cleaned/silver và curated/gold mô tả mức độ xử lý hoặc mục đích sử dụng. Có thể tổ chức các lớp tương tự trong warehouse, lake hoặc lakehouse.

Có ba lớp không tự chứng minh hệ thống là lakehouse. Có lakehouse cũng không buộc mọi tập dữ liệu phải đi qua đúng ba bảng. Mỗi lớp nên có trách nhiệm, hợp đồng dữ liệu, quyền và thời hạn lưu rõ ràng.

## 9. dbt, Spark và DataOps nằm ở đâu?

### 9.1. dbt và lớp biến đổi phân tích

dbt thường được sử dụng để quản lý mô hình SQL, phụ thuộc, kiểm thử và tài liệu trên nền tảng có bộ tích hợp phù hợp. Nó có thể tham gia mô hình hóa trong warehouse hoặc trên engine của một lakehouse.

Việc dùng dbt không quyết định dữ liệu nằm trong loại kiến trúc nào. Phải xem engine, lớp bảng và giao diện thực tế. Những kiểm tra được khai báo cũng cần phản ánh khóa, mức chi tiết và quy tắc nghiệp vụ quan trọng.

### 9.2. Spark và xử lý phân tán

Spark có thể tham gia nạp, biến đổi, xử lý dữ liệu lớn hoặc các luồng dữ liệu theo cơ chế phù hợp. Nó có thể đọc và ghi nhiều hệ thống nhưng khả năng cụ thể phụ thuộc kết nối, định dạng và cấu hình.

Dùng Spark để đọc tệp không tự tạo giao dịch bảng. Dùng Spark để ghi một định dạng bảng cũng chưa đủ nếu engine đọc khác không hỗ trợ cùng tính năng. Cần xác định giao diện và phiên bản được hỗ trợ trong kiến trúc.

### 9.3. DataOps và vận hành xuyên kiến trúc

Các trách nhiệm chung vẫn gồm quản lý phiên bản, kiểm thử, triển khai, điều phối, quan sát, lineage và phục hồi. Với lake hoặc lakehouse, có thể phải chú ý thêm việc tổ chức tệp và bảo trì metadata. Với warehouse, có thể phải chú ý phân bổ truy vấn, chi phí và phạm vi dữ liệu ngoài nền tảng.

Không nên coi dịch vụ được quản lý là không cần vận hành. Nhóm vẫn phải vận hành sản phẩm dữ liệu: xử lý thay đổi nguồn, kiểm tra kết quả, quản lý quyền, hỗ trợ người dùng và tính lại dữ liệu khi cần.

## 10. Quy trình lựa chọn và kiểm chứng

### Bước 1: Ghi yêu cầu sử dụng

Nêu người dùng, kiểu truy vấn, dữ liệu, độ trễ, khối lượng, đồng thời, cập nhật, xóa, lịch sử và quyền. Phân biệt ràng buộc bắt buộc với ưu tiên.

### Bước 2: Xem năng lực hiện có

Hệ thống đang dùng, kỹ năng, quy trình vận hành và các giao diện nguồn ảnh hưởng mạnh tới chi phí và rủi ro. Một thiết kế tối ưu về lý thuyết nhưng đội ngũ không thể hỗ trợ có thể không phù hợp.

### Bước 3: Chọn ít phương án có lý do

Không cần thử mọi nền tảng. Chọn những phương án có khả năng đáp ứng nhu cầu và nêu rõ vì sao một phương án bị loại. Tránh dựng cả warehouse lẫn lakehouse chỉ vì chưa quyết định nguồn dữ liệu nào phục vụ ai.

### Bước 4: Thử trên tải và tình huống đại diện

| Nội dung thử | Bằng chứng cần có |
|---|---|
| Nạp và cập nhật | Tốc độ đầu cuối, độ mới, xử lý bản sao, cập nhật và xóa |
| Truy vấn | Phân vị thời gian đáp ứng với mức đồng thời và dữ liệu đại diện |
| Tính nhất quán | Người đọc thấy trạng thái nào khi có ghi hoặc lỗi giữa chừng |
| Nhiều engine | Đọc/ghi đúng phiên bản bảng, schema và quyền theo thiết kế |
| Phục hồi | Khôi phục dữ liệu cùng thời gian và phạm vi có thể mất |
| Nạp bù | Đúng kết quả, không xung đột với luồng thường kỳ |
| Vận hành | Quan sát, cảnh báo, runbook và khả năng người khác xử lý |
| Chi phí | Tài nguyên, lưu trữ, truyền, bảo trì và công sức |

### Bước 5: Ghi quyết định cùng giới hạn

Nêu kiến trúc được chọn, bằng chứng, giả định, trách nhiệm vận hành và điều kiện xem xét lại. Nếu chưa thử tải đồng thời hoặc chưa xác minh giao dịch nhiều bảng, ghi rõ điều đó; không biến một tính năng được quảng bá thành kết luận nghiệm thu.

## 11. Bài tập lựa chọn theo nhu cầu

### 11.1. Đề bài

Xét ba tình huống độc lập sau. Các con số là dữ kiện học tập giả định, không đại diện cho giới hạn hay hiệu năng của một sản phẩm.

**A — Phân tích kinh doanh.** Một công ty có dữ liệu bán hàng, sản phẩm và khách hàng dạng bảng. Có 60 người dùng BI, tối đa 15 truy vấn hoạt động đồng thời trong bộ tải dự kiến. Báo cáo cần cập nhật mỗi 30 phút. Đội ngũ quen SQL và đã có quy trình triển khai mô hình phân tích. Chưa có nhu cầu lưu ảnh hoặc chạy mô hình xử lý chuyên biệt.

**B — Nghiên cứu nội dung.** Một nhóm giữ 80 TB ảnh và văn bản, cùng các bảng nhãn và metadata. Họ dùng nhiều thư viện xử lý để thử nghiệm, cần tái hiện phiên bản bộ dữ liệu đã dùng cho một lần huấn luyện. Các bảng nhỏ về thống kê cần được truy vấn SQL; chưa có yêu cầu BI đồng thời cao.

**C — Dữ liệu bảng dùng chung.** Một tổ chức đã có lake với dữ liệu sự kiện và các pipeline xử lý phân tán. Họ muốn SQL và các tác vụ xử lý cùng dùng những bảng đã chuẩn hóa, có cập nhật và xóa. Nhóm muốn giảm sao chép nhưng chưa kiểm tra hai engine có hỗ trợ cùng cơ chế bảng hay không. Người dùng BI cần P95 truy vấn dưới 8 giây ở mức đồng thời đại diện đã định nghĩa.

Với mỗi tình huống:

1. Chọn hướng kiến trúc ban đầu và giải thích bằng nhu cầu.
2. Nêu ít nhất ba khả năng phải kiểm chứng trước khi chốt.
3. Chỉ ra một suy luận sai dễ mắc nếu chỉ dựa vào tên warehouse, lake hoặc lakehouse.

### 11.2. Phần tự đối chiếu

**A:** Warehouse là ứng viên phù hợp để thử vì nhu cầu chủ yếu là mô hình bảng, SQL và BI. Nếu một lakehouse hiện có đáp ứng tốt thì vẫn có thể so sánh, nhưng đề không tạo nhu cầu bắt buộc xây lake. Cần đo truy vấn với 15 truy vấn đồng thời, độ mới đầu cuối 30 phút, cập nhật/xóa, chi phí và khả năng vận hành. Suy luận sai là “warehouse tự làm dữ liệu đúng và không cần kiểm tra”.

**B:** Lake là hướng tự nhiên để tổ chức ảnh, văn bản và các manifest phiên bản. Các bảng nhãn và metadata có thể cần một lớp bảng hoặc hệ thống phục vụ phù hợp. Cần kiểm chứng khả năng định danh và tái hiện tập dữ liệu, quyền, lưu giữ, tính nhất quán giữa tệp và nhãn, cùng truy vấn metadata. Suy luận sai là “đã giữ đủ tệp thì đã tái hiện được bộ dữ liệu”: còn cần biết phiên bản tệp, nhãn, bước lọc và những quy tắc liên quan.

**C:** Lakehouse là hướng đáng đánh giá vì có nhu cầu quản lý bảng trên lake với nhiều engine và cập nhật/xóa. Trước hết phải xác minh tính tương thích của engine, định dạng bảng, catalog, đường ghi và quyền. Sau đó đo P95 dưới 8 giây với tải đại diện, kiểm tra ghi đồng thời, phục hồi và bảo trì. Nếu không đạt nhu cầu BI, có thể cần tối ưu hoặc một lớp phục vụ riêng với chi phí đồng bộ được giải thích. Suy luận sai là “hai engine đọc cùng tệp nên chắc chắn cùng hỗ trợ cập nhật và giao dịch”.

Không có đủ dữ kiện để khẳng định một sản phẩm cụ thể đáp ứng các tình huống. Bài tập yêu cầu chọn hướng thử nghiệm có lý do, sau đó xác định bằng chứng cần thu thập.

## 12. Câu hỏi tự kiểm tra

- Vì sao một thư mục tệp cột chưa tự là một bảng có giao dịch?
- Những thành phần nào phải phối hợp để nhiều engine cùng đọc và ghi một bảng nhất quán?
- Khi nào lưu dữ liệu nguồn trong lake và phục vụ BI qua warehouse có lý do rõ ràng?
- Vì sao tính năng lịch sử bảng chưa tự thay thế bản sao lưu và kế hoạch phục hồi?
- Nếu một nền tảng có khả năng cập nhật nhanh nhưng BI chậm khi đồng thời cao, cần kiểm chứng hoặc thay đổi lớp nào?
- Quản trị và kiểm tra chất lượng vẫn cần được thiết kế ra sao khi dùng dịch vụ được quản lý?

Một lựa chọn kiến trúc có cơ sở gắn từng thành phần với nhu cầu phục vụ và trách nhiệm vận hành. Warehouse, lake và lakehouse cung cấp những cách tổ chức khác nhau; Data Engineer cần kiểm chứng các khả năng thực tế, giữ ngữ nghĩa dữ liệu rõ ràng và chọn mức phức tạp mà tổ chức có thể duy trì.