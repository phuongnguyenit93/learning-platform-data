# Các thành phần thu thập, lưu trữ, xử lý và cung cấp dữ liệu

Một báo cáo doanh số chỉ đáng tin khi hệ thống biết lấy dữ liệu từ đâu, giữ lại điều gì, biến đổi theo quy tắc nào và phục vụ kết quả cho ai. Bốn thành phần **thu thập, lưu trữ, xử lý và cung cấp dữ liệu** tạo nên đường đi đó. Kỹ thuật dữ liệu kết nối chúng thành một hệ thống có thể kiểm tra, vận hành và khôi phục khi xảy ra lỗi.

Trong chương tổng quan kỹ thuật dữ liệu, bài này giúp bạn:

- Phân biệt trách nhiệm và đầu ra của bốn thành phần chính.
- Giải thích vì sao một công cụ hoặc một nền tảng có thể đảm nhiệm nhiều thành phần.
- Theo dõi dữ liệu qua một ví dụ có bản ghi trùng, cập nhật trạng thái và dữ liệu đến muộn.
- Nhận diện vai trò xuyên suốt của điều phối, chất lượng dữ liệu, metadata, lineage và DataOps.
- Lựa chọn kiến trúc ban đầu dựa trên yêu cầu sử dụng, độ trễ và khả năng vận hành.

## 1. Nhìn hệ thống qua đường đi của dữ liệu

Giả sử một doanh nghiệp bán hàng có cơ sở dữ liệu đơn hàng, ứng dụng phát sinh sự kiện và các tệp danh mục sản phẩm từ đối tác. Nhóm phân tích cần bảng tổng hợp theo ngày; nhóm vận hành cần theo dõi đơn hàng mới trong vài phút. Dữ liệu nguồn giống nhau nhưng yêu cầu cung cấp khác nhau.

```mermaid
flowchart LR
    A[Nguồn: cơ sở dữ liệu, API, sự kiện, tệp] --> B[Thu thập: snapshot, incremental, CDC]
    B --> C[Lưu trữ: dữ liệu gốc và bảng đã quản lý]
    C --> D[Xử lý: chuẩn hóa, kết hợp, kiểm tra, tổng hợp]
    D --> E[Lưu trữ kết quả đã xử lý]
    E --> F[Cung cấp: SQL, BI, API, sản phẩm dữ liệu]
    E --> D
    G[Điều phối, metadata, lineage, chất lượng, bảo mật, giám sát] -.-> B
    G -.-> C
    G -.-> D
    G -.-> F
```

Sơ đồ thể hiện các **trách nhiệm logic**, không bắt buộc mỗi ô tương ứng với một máy chủ hoặc một sản phẩm. Một kho dữ liệu có thể vừa lưu bảng, vừa thực thi SQL, vừa phục vụ công cụ BI. Một nền tảng lakehouse có thể tổ chức dữ liệu trên object storage và cho nhiều bộ máy tính toán cùng truy cập qua cơ chế quản lý bảng phù hợp.

Lưu trữ xuất hiện ở nhiều vị trí vì dữ liệu thường được giữ lại cả trước lẫn sau xử lý. Đường đi cũng không luôn là một chuỗi duy nhất: một nguồn có thể cấp dữ liệu cho nhiều nhánh; dữ liệu đã xử lý có thể trở thành đầu vào của bước tiếp theo.

| Thành phần | Câu hỏi chính | Đầu ra điển hình | Rủi ro khi làm thiếu |
| --- | --- | --- | --- |
| Thu thập | Lấy dữ liệu nào, bằng cách nào, đến vị trí nào rồi? | Tệp đầu vào, sự kiện, bảng thay đổi, metadata nguồn | Mất bản ghi, trùng bản ghi, gây tải cho nguồn |
| Lưu trữ | Giữ dữ liệu ở đâu, dưới cấu trúc nào, trong bao lâu? | Tệp, bảng, phân vùng, phiên bản, danh mục dữ liệu | Khó tìm dữ liệu, mất khả năng tái xử lý, truy vấn đắt |
| Xử lý | Quy tắc nào biến dữ liệu đầu vào thành kết quả có nghĩa? | Bảng chuẩn hóa, mô hình nghiệp vụ, chỉ số | Sai phép nối, sai đơn vị, sai mức chi tiết |
| Cung cấp | Ai sử dụng kết quả và cần giao diện gì? | View SQL, bảng phân tích, dashboard, API | Số liệu khó dùng, chậm, lộ dữ liệu, nhiều cách hiểu |

## 2. Thu thập: đưa dữ liệu vào với ngữ nghĩa rõ ràng

Thu thập dữ liệu, hay ingestion, đưa dữ liệu từ nguồn vào phạm vi mà nền tảng có thể kiểm soát. Thành công không chỉ là “kết nối được”. Hệ thống còn phải biết đã nhận đủ chưa, bản ghi thuộc nguồn nào và cần làm gì khi phải đọc lại.

### 2.1. Các kiểu thu thập thường gặp

**Snapshot** lấy trạng thái dữ liệu tại một thời điểm hoặc trong một cửa sổ xuất dữ liệu. Cách này dễ bắt đầu với nguồn nhỏ và phù hợp cho lần nạp đầu. Với bảng lớn, việc quét toàn bộ có thể tốn thời gian, tăng tải cho hệ thống giao dịch và làm kết quả thiếu nhất quán nếu nguồn thay đổi trong lúc đọc mà cơ chế xuất không bảo đảm ảnh chụp nhất quán.

**Thu thập tăng dần** chỉ đọc phần mới hoặc thay đổi kể từ một mốc đã lưu, chẳng hạn cột `updated_at` hoặc số thứ tự tăng dần. Mốc này thường được gọi là checkpoint hoặc watermark của quá trình thu thập. Cần xử lý các bản ghi có cùng thời điểm cập nhật và chỉ tiến mốc sau khi dữ liệu đã được ghi bền vững. Chỉ lọc theo `updated_at` thường không đủ để nhận biết bản ghi đã bị xóa vật lý khỏi nguồn.

**Change Data Capture, viết tắt CDC**, thu nhận thay đổi như insert, update và delete. Một số cách triển khai đọc nhật ký giao dịch; cách khác dựa vào truy vấn hoặc cơ chế khác của nguồn. Dữ liệu CDC cần được diễn giải theo khóa, loại thao tác và thứ tự hoặc phiên bản thay đổi. Một sự kiện cập nhật là thông tin về sự thay đổi, không mặc nhiên là một giao dịch kinh doanh mới để cộng thêm vào tổng.

**Thu thập sự kiện** nhận các thông điệp do ứng dụng phát sinh, như `OrderPaid` hoặc `PageViewed`. Sự kiện nghiệp vụ và bản ghi CDC phục vụ các mục đích khác nhau: sự kiện thể hiện một hành động theo hợp đồng của ứng dụng, còn CDC thường phản ánh thay đổi ở cấu trúc dữ liệu nguồn. Cả hai đều cần định danh và ngữ nghĩa rõ ràng.

| Kiểu thu thập | Phù hợp khi | Điều cần thiết kế |
| --- | --- | --- |
| Snapshot toàn bộ | Nguồn nhỏ, nạp ban đầu, đối soát định kỳ | Tính nhất quán, thời điểm chụp, tải đọc |
| Tăng dần theo mốc | Có cột hoặc cơ chế nhận biết thay đổi đáng tin | Lưu mốc, xử lý cùng mốc, cửa sổ đọc chồng |
| CDC | Cần theo dõi cập nhật và xóa với độ trễ thấp | Khóa, thứ tự thay đổi, snapshot ban đầu, phục hồi |
| Sự kiện ứng dụng | Cần theo dõi hành vi hoặc quy trình nghiệp vụ | Hợp đồng sự kiện, định danh, trùng lặp, dữ liệu đến muộn |

Nguồn cũng có thể **đẩy** dữ liệu vào nền tảng hoặc để nền tảng **kéo** theo lịch. Đây là một chiều phân loại khác: API có thể được kéo theo lô, còn sự kiện có thể được đẩy liên tục. Không nên đồng nhất “API” với thời gian thực hoặc “tệp” với dữ liệu chỉ xử lý một lần.

### 2.2. Theo lô và liên tục là quyết định về yêu cầu

Xử lý theo lô gom một tập dữ liệu để chạy định kỳ hoặc theo nhu cầu. Xử lý luồng tiếp nhận và xử lý dữ liệu đang tiếp tục đến; một số hệ thống triển khai bằng các lô nhỏ. Cả hai vẫn cần lưu trữ, kiểm tra chất lượng và khôi phục khi lỗi.

Nếu báo cáo chỉ cần cập nhật mỗi sáng, một pipeline theo lô có thể đáp ứng tốt. Nếu nhóm vận hành cần phản ứng trong vài phút, một nhánh thu thập liên tục hoặc chạy lô nhỏ thường xuyên có thể phù hợp hơn. Quyết định cần dựa trên **độ trễ đầu cuối mà người dùng cần**, thay vì chỉ tốc độ một công cụ có thể đạt được.

Độ trễ đầu cuối gồm thời gian chờ tại nguồn, thu thập, ghi dữ liệu, xử lý, cập nhật lớp cung cấp và làm mới giao diện người dùng. Chạy xử lý mỗi phút không bảo đảm dashboard mới mỗi phút nếu nguồn chỉ xuất tệp một lần mỗi ngày.

### 2.3. Dữ liệu đi cùng metadata thu thập

Một vùng tiếp nhận nên giữ đủ thông tin để truy vết và đọc lại:

- Hệ thống, bảng hoặc luồng nguồn.
- Khóa bản ghi hoặc định danh sự kiện, khi nguồn có cung cấp.
- Thời gian xảy ra hoặc có hiệu lực tại nguồn và thời gian nền tảng nhận dữ liệu.
- Phiên bản lược đồ và phiên bản hoặc thứ tự thay đổi, nếu có.
- Mã lần nạp, vị trí nguồn hoặc thông tin checkpoint cần thiết.

Không dùng thời gian tiếp nhận thay cho thời gian nghiệp vụ mà không nêu rõ. Một đơn hàng phát sinh cuối ngày hôm trước có thể chỉ đến nền tảng vào sáng hôm sau.

## 3. Lưu trữ: giữ dữ liệu để đọc, xử lý lại và quản trị

Lưu trữ giải quyết cả vấn đề vật lý lẫn logic. Nơi đặt byte dữ liệu, cách tổ chức bảng và quyền hiểu hoặc sửa bảng là những câu hỏi liên quan nhưng khác nhau.

### 3.1. Ba lớp cần phân biệt

| Lớp | Vai trò | Ví dụ khái niệm |
| --- | --- | --- |
| Phương tiện lưu trữ | Giữ dữ liệu bền vững | Object storage, hệ thống tệp phân tán, lưu trữ do kho dữ liệu quản lý |
| Cấu trúc dữ liệu | Quy định cách dữ liệu được biểu diễn và cập nhật | Tệp cột, bảng, phân vùng, định dạng bảng có metadata giao dịch |
| Catalog và metadata | Giúp tìm, hiểu và quản lý đối tượng dữ liệu | Tên bảng, lược đồ, vị trí, chủ sở hữu, mô tả, nhãn nhạy cảm |

Parquet là một định dạng tệp theo cột. Chỉ đặt nhiều tệp Parquet vào một thư mục chưa tự tạo ra đầy đủ các khả năng giao dịch, kiểm soát cập nhật đồng thời hay quản lý phiên bản của một hệ thống bảng. Các khả năng đó cần cơ chế quản lý bảng và bộ máy truy cập hỗ trợ tương ứng.

### 3.2. Kho dữ liệu, data lake và lakehouse

**Kho dữ liệu, hay data warehouse**, tổ chức và phục vụ dữ liệu cho phân tích, thường cung cấp SQL, mô hình bảng và khả năng quản trị tập trung. Tùy hệ thống, lưu trữ có thể được nền tảng quản lý trực tiếp hoặc tích hợp với nguồn dữ liệu bên ngoài.

**Data lake** thường lưu dữ liệu trên một nền lưu trữ có khả năng mở rộng, giữ được nhiều dạng dữ liệu và nhiều mức độ xử lý. Tính linh hoạt này cần đi kèm catalog, kiểm soát chất lượng, quyền truy cập và quy tắc tổ chức; nếu thiếu, việc có nhiều dữ liệu không đồng nghĩa với việc tìm được dữ liệu dùng được.

**Lakehouse** kết hợp lưu trữ theo hướng data lake với các cơ chế quản lý bảng và phục vụ phân tích có cấu trúc. Lựa chọn cụ thể phụ thuộc bộ máy tính toán, định dạng bảng, catalog và công cụ cung cấp tương thích với nhau.

Đây là các hướng kiến trúc có thể cùng tồn tại. Một doanh nghiệp có thể giữ dữ liệu gốc trong data lake và cung cấp bảng nghiệp vụ qua kho dữ liệu. Không cần chuyển toàn bộ hệ thống sang một kiến trúc duy nhất chỉ để có đủ bốn thành phần của pipeline.

### 3.3. Tổ chức theo mức độ xử lý

Một cách tổ chức phổ biến là chia dữ liệu thành các vùng:

1. **Vùng gốc hoặc tiếp nhận:** giữ dữ liệu gần với biểu diễn nguồn, kèm metadata cần thiết để truy vết và tái xử lý.
2. **Vùng chuẩn hóa:** thống nhất kiểu dữ liệu, định danh, đơn vị, xử lý trùng và phản ánh thay đổi của nguồn.
3. **Vùng nghiệp vụ hoặc phục vụ:** xây dựng bảng có ý nghĩa với người sử dụng, như đơn hàng hiện hành hoặc tổng hợp theo ngày.

Các tên như bronze, silver và gold là quy ước tổ chức, không phải bảo đảm chất lượng tự động. Cần mô tả rõ đầu vào, đầu ra, quy tắc và điều kiện chấp nhận của từng vùng.

Giữ dữ liệu gốc giúp sửa logic rồi chạy lại. Tuy nhiên, “giữ nguyên dữ liệu gốc” không có nghĩa là lưu vô thời hạn hoặc bỏ qua bảo mật. Thời hạn lưu, phạm vi truy cập và cách xử lý dữ liệu nhạy cảm phải phù hợp yêu cầu quản trị của tổ chức.

### 3.4. Thiết kế lưu trữ theo cách truy cập

Các quyết định như phân vùng, sắp xếp dữ liệu, kích thước tệp và cách cập nhật bảng ảnh hưởng đến chi phí đọc và ghi. Ví dụ, báo cáo thường lọc theo ngày có thể hưởng lợi từ tổ chức dữ liệu theo ngày phù hợp. Nhưng phân vùng quá nhỏ có thể tạo nhiều tệp nhỏ và tăng chi phí quản lý.

Cần phân biệt phân vùng theo **ngày tiếp nhận** với **ngày nghiệp vụ**. Phân vùng tiếp nhận giúp quản lý lần nạp; phân vùng nghiệp vụ có thể thuận tiện cho báo cáo. Khi dữ liệu đến muộn, một lần nạp hôm nay vẫn có thể yêu cầu cập nhật kết quả của ngày trước.

## 4. Xử lý: biến bản ghi thành thông tin có nghĩa

Xử lý dữ liệu bao gồm chuẩn hóa kiểu, làm sạch, kết hợp, áp dụng quy tắc nghiệp vụ và tính chỉ số. Một phép tính chạy thành công vẫn có thể tạo kết quả sai nếu mức chi tiết hoặc ý nghĩa của dữ liệu đầu vào bị hiểu sai.

### 4.1. Xác định mức chi tiết trước khi biến đổi

Mức chi tiết, hay grain, trả lời câu hỏi: **một dòng của bảng đại diện cho điều gì?**

- Bảng thay đổi đơn hàng: một dòng là một thay đổi được nguồn phát ra.
- Bảng đơn hàng hiện hành: một dòng là trạng thái mới nhất của một đơn hàng.
- Bảng dòng hàng: một dòng là một sản phẩm trong một đơn hàng.
- Bảng tổng hợp: một dòng là một ngày và một nhóm phân tích cụ thể.

Nếu nối bảng một dòng mỗi đơn hàng với bảng nhiều dòng hàng, giá trị tổng của đơn có thể bị lặp. Cộng giá trị tổng đơn sau phép nối đó có thể làm tăng sai kết quả. Cần xác định lại grain và quy tắc tổng hợp trước khi viết truy vấn.

### 4.2. Những bước xử lý thường gặp

Một chuỗi biến đổi có thể gồm:

1. Kiểm tra cấu trúc và phân loại dữ liệu chưa đọc được.
2. Chuẩn hóa kiểu, múi giờ và đơn vị.
3. Loại bản ghi trùng theo định danh hoặc phiên bản phù hợp.
4. Áp dụng insert, update và delete theo ngữ nghĩa nguồn.
5. Kết hợp với dữ liệu tham chiếu hoặc bảng danh mục.
6. Tính kết quả nghiệp vụ và kiểm tra đầu ra.
7. Ghi kết quả theo cơ chế tránh công bố trạng thái dở dang.

Dữ liệu không đạt điều kiện có thể được đưa vào vùng cách ly để điều tra và xử lý lại. Cần ghi rõ lý do cùng metadata truy vết; âm thầm loại bỏ sẽ khiến số liệu thiếu mà khó giải thích.

### 4.3. ETL và ELT

Với **ETL**, dữ liệu được trích xuất, biến đổi rồi nạp vào đích phục vụ chính. Với **ELT**, dữ liệu được nạp vào nền tảng đích trước, sau đó biến đổi bằng năng lực tính toán của nền tảng. Trên thực tế, một hệ thống có thể kết hợp cả hai: loại thông tin không được phép thu thập trước khi nạp, rồi xây dựng mô hình phân tích trong kho dữ liệu.

Hai thuật ngữ này mô tả thứ tự trách nhiệm, không tự quyết định chất lượng hay công nghệ bắt buộc. Việc có bước lọc nhẹ khi thu thập cũng không khiến toàn bộ kiến trúc chỉ thuộc về một nhãn duy nhất.

### 4.4. Vị trí của dbt và Spark

Trong phạm vi mô-đun kỹ thuật dữ liệu này:

- **dbt** hữu ích cho việc tổ chức các mô hình biến đổi dữ liệu, khai báo phụ thuộc, kiểm thử và tài liệu hóa trong những môi trường mà công cụ hỗ trợ. Bộ máy của nền tảng đích thực thi phần tính toán tương ứng; dbt không thay thế mọi chức năng thu thập dữ liệu nguồn.
- **Spark** là bộ máy tính toán phân tán có thể thực hiện nhiều kiểu biến đổi dữ liệu, bao gồm tác vụ theo lô và xử lý luồng thông qua các giao diện phù hợp. Spark cần đọc từ nguồn và ghi vào đích được cấu hình; bản thân bộ máy tính toán không thay thế hệ thống lưu trữ bền vững hay toàn bộ lớp điều phối.

Việc chọn công cụ cần theo dữ liệu, năng lực đội ngũ, hệ thống đang có và yêu cầu vận hành. Không phải pipeline nào cũng cần cả dbt và Spark.

## 5. Cung cấp: biến kết quả thành dữ liệu người dùng có thể dùng

Lớp cung cấp đưa dữ liệu đã được định nghĩa và kiểm tra đến đúng người hoặc ứng dụng. Đích cuối có thể là bảng SQL, dashboard, API hay một tập dữ liệu được xuất theo hợp đồng.

| Người dùng | Cách cung cấp | Yêu cầu đáng chú ý |
| --- | --- | --- |
| Nhà phân tích | Bảng, view, truy vấn SQL | Định nghĩa rõ, linh hoạt, có lịch sử cần thiết |
| Quản lý nghiệp vụ | Dashboard, chỉ số thống nhất | Dễ hiểu, đủ mới, cùng một cách tính |
| Ứng dụng nội bộ | API hoặc bảng được tối ưu truy cập | Độ trễ truy vấn, độ sẵn sàng, quyền truy cập |
| Nhóm mô hình học máy | Bộ dữ liệu huấn luyện hoặc đặc trưng | Thời điểm có hiệu lực, tránh sử dụng thông tin từ tương lai |
| Đối tác được cấp quyền | Tệp hoặc giao diện chia sẻ dữ liệu | Hợp đồng cấu trúc, lịch giao, phạm vi dữ liệu |

### 5.1. Hợp đồng của đầu ra

Một bảng phục vụ nên có ít nhất:

- Mục đích và người sở hữu chịu trách nhiệm.
- Grain, khóa và ý nghĩa từng trường.
- Cách tính chỉ số, đơn vị và quy ước thời gian.
- Tần suất cập nhật, thời điểm cập nhật gần nhất và phạm vi dữ liệu đã hoàn tất.
- Quyền truy cập, giới hạn sử dụng và cách thông báo thay đổi.

Ví dụ, cột `daily_value` không đủ rõ. Người dùng cần biết đó là giá trị đơn theo ngày tạo, ngày thanh toán hay ngày nhận tiền; đã loại hủy đơn chưa; có gồm phí vận chuyển hay không. Lớp ngữ nghĩa giúp các báo cáo dùng chung định nghĩa thay vì mỗi người tự viết một công thức khác nhau.

### 5.2. Độ mới và tốc độ truy vấn là hai yêu cầu khác nhau

Một dashboard mở trong một giây có thể đang hiển thị dữ liệu của hôm qua. Ngược lại, một bảng cập nhật liên tục có thể cần truy vấn rất lâu nếu chưa được thiết kế cho cách người dùng lọc và tổng hợp.

Vì vậy cần xác định riêng:

- **Độ mới:** kết quả phản ánh dữ liệu nguồn đến thời điểm nào?
- **Độ trễ truy vấn:** người dùng chờ bao lâu để nhận kết quả?
- **Độ sẵn sàng:** giao diện có dùng được vào lúc cần không?
- **Tính nhất quán:** người dùng có nhìn thấy dữ liệu của cùng một đợt công bố không?

Tùy nền tảng, có thể chuẩn bị bảng tổng hợp, materialized view, bộ nhớ đệm hoặc lớp phục vụ riêng. Mỗi lựa chọn đều đi kèm việc cập nhật và theo dõi trạng thái để tránh phục vụ dữ liệu cũ mà người dùng không biết.

## 6. Ví dụ xuyên suốt: từ thay đổi đơn hàng đến bảng theo ngày

Ví dụ sau là dữ liệu giả định phục vụ học tập. Tất cả giá trị tiền dùng đơn vị VND; `order_business_date` đã được nguồn xác định theo ngày nghiệp vụ tại múi giờ `Asia/Ho_Chi_Minh`.

Doanh nghiệp muốn tính **tổng giá trị của các đơn đang có trạng thái `PAID`, phân theo ngày tạo đơn**. Chỉ số này có thể được điều chỉnh khi trạng thái đơn thay đổi; nó không được xem là một định nghĩa doanh thu kế toán.

Hợp đồng nguồn của ví dụ quy định:

- `order_id` xác định duy nhất một đơn hàng.
- `source_version` tăng dần riêng trong từng đơn hàng; phiên bản lớn hơn thay thế phiên bản nhỏ hơn.
- Mỗi thay đổi chứa đầy đủ trạng thái và giá trị đơn tại phiên bản đó.
- Nếu một phiên bản được gửi lại, nội dung nghiệp vụ giống nhau.
- Ví dụ chỉ có thay đổi trạng thái, không có xóa vật lý và không có đổi ngày tạo đơn.

Nền tảng nhận được sáu bản ghi:

| Dòng | order_id | source_version | order_business_date | status | amount_vnd | Thời điểm nhận |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | 1001 | 1 | 2026-05-18 | PAID | 900.000 | 18/05 lúc 10:01 |
| R2 | 1001 | 1 | 2026-05-18 | PAID | 900.000 | 18/05 lúc 10:03 |
| R3 | 1002 | 1 | 2026-05-18 | PAID | 500.000 | 18/05 lúc 11:01 |
| R4 | 1003 | 1 | 2026-05-18 | PAID | 400.000 | 18/05 lúc 12:01 |
| R5 | 1002 | 2 | 2026-05-18 | CANCELLED | 500.000 | 19/05 lúc 08:00 |
| R6 | 1004 | 1 | 2026-05-18 | PAID | 700.000 | 19/05 lúc 08:05 |

R2 là lần gửi lại của R1. R5 là phiên bản mới của đơn 1002. R6 là đơn có ngày nghiệp vụ 18/05 nhưng đến nền tảng vào 19/05.

### 6.1. Mỗi thành phần làm gì trong ví dụ?

**Thu thập** giữ sáu bản ghi và metadata nguồn. Việc nhận lại R1 không được coi là một đơn hàng mới. Checkpoint chỉ được cập nhật sau khi dữ liệu tương ứng đã được lưu theo thiết kế khôi phục.

**Lưu trữ** giữ bản ghi tiếp nhận để truy vết và xây bảng trạng thái hiện hành. Bảng hiện hành có grain một dòng mỗi `order_id`; bảng tiếp nhận có grain một lần nhận thay đổi.

**Xử lý** chọn phiên bản lớn nhất của mỗi đơn rồi mới áp dụng bộ lọc trạng thái. Thứ tự này rất quan trọng: nếu lọc `PAID` trước, bản ghi hủy R5 sẽ bị bỏ và phiên bản đã thanh toán R3 có thể bị giữ sai.

**Cung cấp** xuất bảng theo ngày có định nghĩa chỉ số, đơn vị VND và thời điểm cập nhật. Người dùng biết kết quả ngày 18/05 có thể đổi khi bản ghi đến muộn hoặc trạng thái mới xuất hiện.

### 6.2. Truy vấn minh họa logic xử lý

Giả sử bảng `raw_order_changes` có các cột như trên và thêm `ingested_at`, `ingest_record_id`. `ingest_record_id` là định danh duy nhất của mỗi lần tiếp nhận. Kiểu số tiền là số nguyên VND, còn `order_business_date` là kiểu ngày.

```sql
WITH ranked_changes AS (
    SELECT
        order_id,
        source_version,
        order_business_date,
        status,
        amount_vnd,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY
                source_version DESC,
                ingested_at DESC,
                ingest_record_id DESC
        ) AS row_rank
    FROM raw_order_changes
),
current_orders AS (
    SELECT
        order_id,
        order_business_date,
        status,
        amount_vnd
    FROM ranked_changes
    WHERE row_rank = 1
)
SELECT
    order_business_date,
    COUNT(*) AS paid_order_count,
    SUM(amount_vnd) AS paid_order_value_vnd
FROM current_orders
WHERE status = 'PAID'
GROUP BY order_business_date;
```

Truy vấn dùng cú pháp SQL phổ biến để minh họa ý nghĩa, chưa mô tả một pipeline triển khai đầy đủ. `source_version` quyết định phiên bản nghiệp vụ mới nhất; hai trường sau chỉ chọn ổn định giữa những lần nhận cùng phiên bản. Nếu hai bản ghi có cùng `order_id`, cùng `source_version` nhưng khác nội dung, đó là vi phạm hợp đồng cần được phát hiện; không nên coi việc xếp hạng tùy ý là cách sửa mâu thuẫn.

Truy vấn trên đọc toàn bộ lịch sử có sẵn. Khi chuyển sang xử lý tăng dần, phải duy trì trạng thái hiện hành và cập nhật lại những ngày bị ảnh hưởng. Chỉ lấy bản ghi nhận hôm nay rồi cộng thêm vào tổng hôm qua sẽ không xử lý đúng đơn bị hủy hoặc dữ liệu đến muộn.

### 6.3. Tự tính trước khi đối chiếu

Hãy xác định:

1. Có bao nhiêu đơn hàng khác nhau sau khi nhận đủ R1 đến R6?
2. Tổng giá trị đơn `PAID` của ngày 18/05 là bao nhiêu sau R4? Sau R6?
3. Nếu cộng tất cả các dòng có `status = 'PAID'` trong vùng gốc, kết quả sai ra sao?
4. Những bản ghi đến ngày 19/05 tác động đến phân vùng nghiệp vụ nào?

**Đối chiếu:**

Sau khi nhận đủ dữ liệu có bốn đơn hàng hiện hành: 1001, 1002, 1003 và 1004. Đơn 1002 có phiên bản mới nhất là `CANCELLED` nên không được tính.

- Sau R4, có ba đơn `PAID`: `900.000 + 500.000 + 400.000 = 1.800.000 VND`.
- Sau R6, có ba đơn `PAID`: `900.000 + 400.000 + 700.000 = 2.000.000 VND`.
- Nếu cộng mọi dòng `PAID` trong vùng gốc sau R6, sẽ nhận `3.400.000 VND`: đã tính trùng 900.000 VND của R2 và còn tính 500.000 VND của đơn 1002 đã bị hủy.
- Cả R5 và R6 đều làm thay đổi kết quả ngày nghiệp vụ 18/05, dù được nhận vào ngày 19/05.

Ví dụ cho thấy “đã thu thập đủ sáu dòng” và “đã tính đúng bốn đơn hiện hành” là hai điều kiện khác nhau.

## 7. Các năng lực chạy xuyên suốt bốn thành phần

### 7.1. Điều phối công việc

Điều phối quản lý phụ thuộc, lịch chạy, thử lại và trạng thái của pipeline. Ví dụ, chỉ xây bảng tổng hợp khi dữ liệu đầu vào đã đủ theo điều kiện đã định và bảng chuẩn hóa đã vượt qua kiểm tra cần thiết.

Một sơ đồ phụ thuộc có thể là:

```text
Nạp thay đổi đơn hàng
    -> Kiểm tra dữ liệu tiếp nhận
    -> Cập nhật bảng đơn hàng hiện hành
    -> Kiểm tra khóa và quy tắc nghiệp vụ
    -> Xây bảng theo ngày
    -> Công bố kết quả cho BI
```

Lịch chạy chỉ nói khi nào bắt đầu. Nó không tự chứng minh nguồn đã cung cấp đủ dữ liệu. Độ đầy đủ có thể cần được xác nhận bằng số lượng kỳ vọng, bản ghi đánh dấu hoàn tất hoặc cơ chế đối soát của nguồn.

### 7.2. Chất lượng và quan sát dữ liệu

Kiểm tra nên đặt ở những ranh giới nơi lỗi có thể được phát hiện và xử lý phù hợp:

| Ranh giới | Ví dụ kiểm tra | Cách xử lý có thể áp dụng |
| --- | --- | --- |
| Thu thập vào vùng gốc | Đọc được cấu trúc, có khóa và phiên bản bắt buộc | Cách ly bản ghi lỗi, cảnh báo nguồn |
| Vùng gốc sang bảng hiện hành | Không có phiên bản mâu thuẫn, khóa đầu ra duy nhất | Dừng công bố bảng sai, điều tra hợp đồng |
| Bảng hiện hành sang tổng hợp | Công thức và tổng hợp đúng grain | Kiểm tra lại phép nối, đối soát số liệu |
| Tổng hợp sang người dùng | Độ mới đạt mục tiêu, quyền truy cập đúng | Hiển thị trạng thái cập nhật, cảnh báo vận hành |

Các kiểm tra khác như số tiền không âm chỉ hợp lệ nếu miền nghiệp vụ thực sự yêu cầu điều đó; dữ liệu hoàn tiền hoặc điều chỉnh có thể có quy tắc khác. Kiểm thử tốt xuất phát từ hợp đồng và ý nghĩa dữ liệu.

Theo dõi thời gian chạy hoặc số tác vụ thành công là chưa đủ. Cần quan sát cả số bản ghi, độ trễ dữ liệu, tỷ lệ lỗi, khối lượng bất thường và tình trạng công bố đầu ra. Một tác vụ “thành công” với đầu vào rỗng vẫn có thể khiến báo cáo thiếu dữ liệu.

### 7.3. Metadata và lineage

Metadata cho biết dữ liệu là gì: mô tả, kiểu, đơn vị, chủ sở hữu, nhãn nhạy cảm và quy tắc cập nhật. Lineage cho biết dữ liệu đến từ đâu và phụ thuộc vào bước nào.

Nếu bảng tổng hợp sai do thay đổi trạng thái đơn, lineage giúp tìm lại bảng hiện hành, mô hình biến đổi và nguồn thay đổi. Khi chuẩn bị đổi một cột, lineage cũng giúp xác định báo cáo và người dùng bị ảnh hưởng. Tài liệu thủ công hữu ích nhưng dễ lỗi thời; metadata có thể được kết hợp từ mã, công cụ chạy và thông tin quản trị.

### 7.4. Bảo mật và vận hành DataOps

Quyền truy cập cần được áp dụng ở từng lớp. Người dùng BI thường chỉ cần bảng phục vụ có trường phù hợp; tài khoản thu thập cần quyền đọc nguồn đủ cho nhiệm vụ. Thông tin xác thực nên được quản lý qua cơ chế dành cho bí mật, thay vì đặt trực tiếp trong mã biến đổi.

DataOps tổ chức việc thay đổi và vận hành pipeline thành một quy trình có thể lặp lại: quản lý phiên bản mã, kiểm tra trước khi đưa thay đổi vào môi trường dùng chung, triển khai, giám sát và khôi phục. Đối với dữ liệu, cần tính thêm khả năng chạy lại, backfill và đối soát kết quả vì sửa mã chưa tự sửa những bảng đã được tính sai trước đó.

Tính **idempotent** nghĩa là chạy lại cùng một đầu vào và cùng quy tắc không tạo thêm tác dụng ngoài ý muốn, chẳng hạn cộng trùng doanh số. Có thể đạt mục tiêu này bằng ghi đè phạm vi xác định, cập nhật theo khóa hoặc cơ chế khử trùng phù hợp. Không nên suy ra bảo đảm đầu cuối chỉ từ một tùy chọn giao nhận thông điệp của một thành phần.

## 8. Chọn kiến trúc khởi đầu theo nhu cầu

Trước khi chọn công cụ, hãy ghi lại câu trả lời cho các câu hỏi sau:

1. **Ai dùng dữ liệu và quyết định gì?** Điều này xác định đầu ra, chỉ số và giao diện cung cấp.
2. **Dữ liệu phải mới đến mức nào?** Phân biệt nhu cầu hằng ngày, theo giờ, vài phút hoặc ngắn hơn.
3. **Nguồn cho phép lấy dữ liệu ra sao?** Có snapshot, API, mốc cập nhật, CDC hay sự kiện? Có hạn mức và giới hạn tải nào?
4. **Dữ liệu thay đổi như thế nào?** Có sửa, xóa, trùng, đến muộn hoặc thay đổi cấu trúc không?
5. **Khối lượng và cách truy vấn ra sao?** Cần quét lịch sử lớn hay tra cứu một khóa với độ trễ thấp?
6. **Đội ngũ có thể vận hành mức phức tạp nào?** Ai xử lý sự cố, chi phí và dữ liệu cần chạy lại?

Một phương án khởi đầu cho báo cáo ngày có thể là thu thập tăng dần, giữ vùng gốc, biến đổi trong kho dữ liệu bằng mô hình SQL và cung cấp dashboard. Với xử lý dữ liệu lớn trên object storage, Spark có thể đảm nhận một phần tính toán; với nhiều mô hình SQL phụ thuộc nhau, dbt có thể giúp tổ chức phần biến đổi. Nếu xuất hiện nhu cầu theo dõi đơn hàng trong vài phút, có thể bổ sung nhánh thu thập và xử lý phù hợp rồi đo lại độ trễ đầu cuối.

Các yêu cầu thay đổi có thể dẫn đến nhiều nhánh cung cấp nhưng vẫn nên dùng chung định nghĩa nghiệp vụ và có khả năng đối soát. Hai dashboard cập nhật theo nhịp khác nhau không nên âm thầm sử dụng hai định nghĩa “đơn đã thanh toán” khác nhau.

## 9. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu chính xác hơn |
| --- | --- |
| Thu thập thành công nghĩa là số liệu đã đúng | Cần xử lý ngữ nghĩa, kiểm tra chất lượng và đối soát |
| Lưu nhiều tệp nghĩa là đã có lakehouse | Cần thiết kế quản lý bảng, catalog, truy cập và vận hành phù hợp |
| Một dòng nguồn luôn tương ứng một thực thể | Một thực thể có thể tạo nhiều phiên bản và nhiều lần nhận |
| Cập nhật liên tục luôn tốt hơn theo lô | Chọn theo nhu cầu độ mới, chi phí và năng lực vận hành |
| dbt, Spark hoặc công cụ điều phối tự làm toàn bộ pipeline | Mỗi công cụ có trách nhiệm và ranh giới cần tích hợp |
| Ghi được dữ liệu là đã phục vụ được người dùng | Còn cần định nghĩa, hiệu năng, quyền truy cập và trạng thái cập nhật |
| Chỉ cần sửa logic rồi chạy lại | Cần kiểm soát ghi đầu ra, backfill và ảnh hưởng đến kết quả đã công bố |

## 10. Bài tập vận dụng

Một nhóm bán lẻ cần báo cáo đơn hàng mỗi sáng và bảng theo dõi vận hành cập nhật trong năm phút. Nguồn có khóa đơn hàng, phiên bản tăng dần cho từng đơn, trạng thái và thời điểm tạo; một số thay đổi có thể đến muộn sang ngày kế tiếp.

Hãy phác thảo kiến trúc bằng bốn trách nhiệm thu thập, lưu trữ, xử lý và cung cấp. Với mỗi trách nhiệm, ghi một đầu ra cụ thể và một điều kiện kiểm tra. Sau đó trả lời:

- Vùng nào giữ dữ liệu để có thể chạy lại sau khi sửa quy tắc?
- Tại sao bảng trạng thái hiện hành khác bảng thay đổi nhận từ nguồn?
- Làm thế nào để một cập nhật hôm nay sửa đúng kết quả của ngày hôm trước?
- Mục tiêu năm phút được đo ở đâu và gồm những chặng nào?
- Khi nào được công bố bảng tổng hợp mới cho người dùng?

**Gợi ý tự đánh giá:** một phương án hợp lý cần giữ được metadata nguồn, diễn giải đúng phiên bản, có cơ chế cập nhật lại ngày bị ảnh hưởng và công bố đầu ra sau các kiểm tra đã định. Mục tiêu năm phút phải được đo từ thời điểm nguồn tạo thay đổi đến lúc người dùng đọc được kết quả, với quy ước đo và phạm vi cam kết rõ ràng. Công cụ cụ thể có thể khác nhau, nhưng trách nhiệm của từng thành phần và cách phát hiện sai lệch phải giải thích được.
