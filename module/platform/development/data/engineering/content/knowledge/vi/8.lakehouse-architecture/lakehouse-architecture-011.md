# Thiết kế quản trị catalog và quyền truy cập bảng

Một bảng được gắn nhãn “hạn chế” trong catalog vẫn có thể bị đọc trực tiếp từ nơi lưu trữ nếu người dùng giữ thông tin xác thực đủ rộng. Một chính sách lọc vùng cũng có thể làm lộ dữ liệu tenant khác nếu chỉ kiểm tra vùng. Quản trị có tác dụng khi metadata, danh tính, quyền và các đường truy cập cùng thực thi một hợp đồng rõ ràng.

Trong lakehouse, nhiều engine có thể dùng chung bảng và lưu trữ. Data Engineer cần thiết kế quyền cho Spark, các engine được dbt sử dụng, công cụ BI, pipeline theo lô hoặc thời gian thực và hoạt động bảo trì. Catalog hỗ trợ định danh, khám phá và có thể tham gia thực thi chính sách; DataOps, kiểm tra và audit giúp duy trì những điều kiện đó qua thay đổi.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt quản trị metadata với thực thi quyền truy cập.
- Xác định chủ sở hữu và trách nhiệm ở cấp catalog, namespace, bảng và chính sách.
- Thiết kế vai trò cho người dùng, pipeline và vận hành theo nhu cầu.
- Phân biệt quyền đối tượng, lọc hàng, hạn chế cột và masking.
- Kiểm tra các đường truy cập qua nhiều engine, storage và dữ liệu dẫn xuất.
- Quản lý cấp, thay đổi, thu hồi quyền và bằng chứng kiểm chứng.

## 2. Catalog có thể làm gì và không tự làm gì?

| Trách nhiệm | Nội dung | Điều cần xác minh |
|---|---|---|
| Định danh | Namespace, tên bảng, định danh và vị trí/metadata liên quan | Các engine có thực sự dùng cùng bảng không? |
| Khám phá | Mô tả, chủ sở hữu, nhãn, glossary và liên kết | Metadata nào được hiển thị cho ai? |
| Quản lý giao diện | Schema, thay đổi và các thao tác đối tượng tùy nền tảng | Ai có quyền tạo, sửa, đổi tên, xóa hoặc chuyển sở hữu? |
| Chính sách | Quyền, nhãn, hàng/cột hoặc các kiểm soát được hỗ trợ | Chính sách được thực thi ở engine/đường truy cập nào? |
| Audit và lineage | Bằng chứng truy cập và quan hệ nguồn–đích theo khả năng tích hợp | Có bao phủ mọi đường và giữ đúng danh tính không? |

Một dịch vụ có thể đóng gói nhiều chức năng; một triển khai khác có nhiều thành phần cùng đảm nhiệm. Kiến trúc phải chỉ rõ nơi ra quyết định và nơi cưỡng chế thực tế.

Mô tả “dữ liệu nhạy cảm” không tự là một lệnh cấm đọc. Lineage đầy đủ cũng không tự cấp hoặc thu hồi quyền. Cần liên kết metadata với chính sách và các giao diện được hỗ trợ.

## 3. Xác định đối tượng, danh tính và hành động

### 3.1. Các đối tượng cần bảo vệ

- Catalog và namespace/schema.
- Bảng, view và các đối tượng dẫn xuất.
- Metadata schema, thống kê, đường dẫn hoặc lịch sử.
- Dữ liệu ở storage, snapshot và bản sao.
- Tác vụ, cấu hình, checkpoint, cache và log liên quan.
- Chính sách, quyền sở hữu và cơ chế cấp thông tin xác thực.

Quyền thay metadata có thể ảnh hưởng cả bảng dù không trực tiếp sửa mọi tệp. Một người được đổi vị trí bảng hoặc chính sách có thể tác động lớn; cần xem đó là hành động quản trị riêng với đọc dữ liệu.

### 3.2. Danh tính con người và workload

Người dùng cần được ánh xạ từ hệ thống định danh tới nhóm/vai trò. Pipeline nên dùng danh tính workload phù hợp thay vì dùng chung tài khoản cá nhân của người triển khai.

Cần biết engine thực thi dưới danh tính nào: người gọi, chủ sở hữu view, tài khoản dịch vụ hay một cơ chế được ủy quyền. Một công cụ BI dùng chung tài khoản có thể làm chính sách theo người dùng không còn nhận được danh tính đúng nếu thiết kế không truyền và xác minh ngữ cảnh.

Không dùng một tham số query do client tự khai như `tenant_id` làm bằng chứng duy nhất về tenant được phép. Ngữ cảnh quyền phải đến từ danh tính và cơ chế tin cậy đã xác định.

### 3.3. Hành động phải được tách rõ

| Nhóm hành động | Ví dụ |
|---|---|
| Khám phá | Biết bảng tồn tại, xem schema hoặc mô tả |
| Đọc | Query bảng/view, đọc lịch sử hoặc export |
| Ghi dữ liệu | Insert, update, delete, merge theo phạm vi |
| Quản lý đối tượng | Create, alter, drop, đổi vị trí hoặc thuộc tính |
| Bảo trì | Compaction, hết hạn snapshot, dọn metadata/tệp theo cơ chế |
| Quản lý quyền | Grant/revoke, sửa chính sách, chuyển sở hữu |
| Vận hành | Chạy tác vụ, điều tra, phục hồi theo phạm vi được giao |

Không phải nền tảng nào cũng chia các quyền giống bảng trên. Cần ánh xạ vào những quyền thực tế và kiểm tra các quyền kéo theo. Quyền sở hữu có thể bao hàm nhiều hành động tùy hệ thống; không xem nó như một nhãn quản lý vô hại.

## 4. Ranh giới thực thi trong một lakehouse

```mermaid
flowchart LR
    A[Người dùng hoặc workload] --> B[Định danh và ngữ cảnh tin cậy]
    B --> C[Engine truy vấn/ghi]
    C --> D[Catalog và chính sách được tích hợp]
    C --> E[Lưu trữ dữ liệu]
    D -. quyết định/metadata theo kiến trúc .-> C
    F[Đường truy cập trực tiếp storage] --> E
    G[Audit và giám sát] -.-> B
    G -.-> C
    G -.-> D
    G -.-> E
```

Nếu F được phép cho cùng người dùng mà không có kiểm soát tương đương, họ có thể đọc tệp ngoài chính sách bảng. Một view hạn chế không ngăn đường trực tiếp đó.

Tùy nền tảng, có thể dùng quyền storage giới hạn cho engine, cấp thông tin xác thực có phạm vi hoặc những cơ chế tích hợp khác. Cần kiểm chứng cách danh tính được chuyển qua và phạm vi được phép, không giả định mọi catalog tự kiểm soát được mọi client.

Nếu một engine không hỗ trợ chính sách bắt buộc, các lựa chọn có thể là không cấp đường truy cập đó, cung cấp dữ liệu đã được xử lý phù hợp hoặc dùng giao diện khác có bảo đảm cần thiết. Đừng cho ghi/đọc rồi chỉ ghi chú rằng engine không hiểu chính sách.

## 5. Vai trò, thuộc tính và phân trách nhiệm

### 5.1. Quyền theo vai trò

RBAC — quản lý theo vai trò — nhóm các quyền theo công việc, chẳng hạn người nạp, biến đổi, phân tích hoặc quản trị chính sách. Nó giúp tránh cấp lẻ không nhất quán cho từng cá nhân.

Vai trò cần có phạm vi: dự án, miền, môi trường và hành động. Một vai trò “Data Engineer” toàn hệ thống có thể quá rộng nếu chỉ một pipeline cần ghi một bảng.

### 5.2. Quyền theo thuộc tính hoặc ngữ cảnh

Một chính sách có thể dựa trên thuộc tính bảng, danh tính hoặc ngữ cảnh tin cậy: tenant, miền dữ liệu, vùng được phân công hoặc môi trường. Đây thường được mô tả theo hướng ABAC, tùy cơ chế triển khai.

Thuộc tính và nhãn phải có người được quyền thay đổi. Nếu người muốn đọc dữ liệu có thể tự bỏ nhãn nhạy cảm, chính sách theo nhãn không còn tạo ranh giới mong muốn.

### 5.3. Phân trách nhiệm không đồng nghĩa cấm phối hợp

Có thể tách người phát triển pipeline, người sở hữu định nghĩa nghiệp vụ và người quản lý chính sách. Trong nhóm nhỏ, một người có thể mang nhiều trách nhiệm, nhưng quyền và hành động vẫn nên được hiểu và truy vết rõ.

Không cần một quy trình phê duyệt thủ công cho mọi thao tác đọc thường lệ. Mục tiêu là quyền được xác định và tự động hóa trong phạm vi phù hợp, với các thay đổi quyền quan trọng có bằng chứng và trách nhiệm.

## 6. Ma trận quyền mẫu

Ma trận sau là thiết kế khái niệm cho một miền đơn hàng, không phải tập lệnh grant chạy chung mọi nền tảng:

| Vai trò | Raw | Curated/nghiệp vụ | Serving | Catalog/chính sách |
|---|---|---|---|---|
| Workload tiếp nhận | Ghi theo phạm vi nguồn được giao; đọc kiểm tra cần thiết | Không mặc định | Không mặc định | Chỉ metadata cần cho tác vụ |
| Workload biến đổi | Đọc đầu vào được phép | Ghi các bảng được giao | Ghi đầu ra thuộc pipeline nếu được phân công | Không tự quản lý quyền ngoài trách nhiệm |
| Analyst | Không mặc định | Chỉ giao diện được phép theo nhu cầu | Đọc view/bảng đã được hạn chế phù hợp | Khám phá metadata được phép |
| Workload BI | Không mặc định | Đọc những giao diện được chỉ định nếu cần | Đọc theo ngữ cảnh và quyền đã thiết kế | Quyền tối thiểu để mở giao diện |
| Vận hành bảo trì | Theo nhiệm vụ được giao | Thao tác bảo trì/phục hồi theo phạm vi | Theo nhiệm vụ | Không tự có toàn quyền nghiệp vụ chỉ vì vận hành |
| Chủ sở hữu/chính sách | Theo chức năng, không mặc định đọc mọi nội dung | Quản lý định nghĩa hoặc quyền theo phạm vi | Quản lý hợp đồng | Các hành động sở hữu/chính sách được xác định |

“Không mặc định” không có nghĩa không bao giờ được cấp; nó yêu cầu một nhu cầu và phạm vi rõ. Quyền cụ thể phải phù hợp khả năng và các quyền phụ thuộc của nền tảng.

Cần tách môi trường phát triển, thử nghiệm và sản xuất theo điều kiện thực tế. Dùng dữ liệu đã được xử lý phù hợp cho phát triển có thể giảm phạm vi quyền cần cấp, nếu vẫn đáp ứng kiểm chứng.

## 7. Quyền bảng, hàng, cột và masking

### 7.1. Quyền ở cấp đối tượng

Quyền đọc một bảng/view là ranh giới đầu tiên. Quyền xem metadata có thể tách với quyền đọc dữ liệu tùy nền tảng, nhưng tên bảng, tên cột hoặc thống kê cũng có thể cần bảo vệ.

Cần kiểm tra quyền kế thừa, nhóm lồng và quyền công khai/mặc định. Một grant hẹp không có tác dụng thu hẹp nếu người dùng còn một quyền rộng hơn từ nhóm khác.

### 7.2. Lọc hàng

Row-level policy chọn những dòng danh tính được phép thấy. Điều kiện có thể gồm tenant, vùng hoặc một quan hệ phân công được quản lý.

Phải xử lý null và danh tính không có mapping theo chính sách rõ. Không tự cho truy cập toàn bộ khi hệ thống không tìm được vùng của người dùng hoặc dịch vụ ngữ cảnh bị lỗi.

### 7.3. Hạn chế cột

Nếu một nhóm không cần email khách hàng, có thể cung cấp giao diện không có cột đó hoặc quyền cột phù hợp. Đây khác với trả email nhưng che một phần ký tự.

Những cột dùng để join, lọc hoặc xác định danh tính vẫn cần được đánh giá. Tên khó đoán hoặc khóa thay thế không tự làm dữ liệu hết nhạy cảm.

### 7.4. Masking

Masking thay cách biểu diễn giá trị cho một nhóm/ngữ cảnh theo chính sách. Nó có thể phù hợp để cung cấp thông tin hạn chế, nhưng không tự thay thế quyền ở storage, không phải mã hóa và không đảm bảo mọi suy luận từ dữ liệu khác đều bị loại bỏ.

Cần thử cách masking tương tác với lọc, join, tổng hợp, export và cache. Không chỉ kiểm tra một ô hiển thị trong BI rồi kết luận mọi đường được bảo vệ.

## 8. Ví dụ tenant và vùng

### 8.1. Dữ liệu học tập

Một bảng `orders_current` có ba dòng, amount dùng đơn vị giả định của bài:

| Đơn | Tenant | Vùng | Amount | Cột liên hệ |
|---|---|---|---:|---|
| O1 | A | Bắc | 80 | Có, nhưng analyst trong ví dụ không cần đọc |
| O2 | A | Nam | 20 | Có, nhưng analyst trong ví dụ không cần đọc |
| O3 | B | Bắc | 50 | Có, nhưng analyst trong ví dụ không cần đọc |

Không có email hay dữ liệu cá nhân thật được đưa vào fixture.

### 8.2. Chính sách mong muốn

- Analyst A-Bắc chỉ được thấy tenant A và vùng Bắc: O1, tổng 80.
- Analyst A-Toàn-vùng được thấy tenant A: O1/O2, tổng 100.
- Cả hai đọc giao diện không có cột liên hệ theo phạm vi bài.
- Các vai trò này không được đọc trực tiếp raw hoặc storage đầy đủ.

Điều kiện logic cho A-Bắc có thể được mô tả:

```text
row.tenant_id thuộc tập tenant được cấp cho danh tính
AND
row.region_code thuộc tập vùng được cấp trong tenant đó
```

Tập quyền đến từ hệ thống/ngữ cảnh tin cậy, không phải một tham số client tự chọn. Quan hệ tenant–vùng cần được quản lý như một cặp phạm vi; không ghép tùy ý mọi tenant và mọi vùng từ hai danh sách không tương ứng nếu chính sách thực tế có mapping chi tiết.

### 8.3. Lỗi chỉ lọc vùng

Điều kiện chỉ giữ vùng Bắc sẽ trả O1 và O3, tổng 130. Nó đúng theo tên vùng nhưng sai phạm vi tenant của A-Bắc.

Không sửa bằng cách yêu cầu người dùng nhớ thêm `WHERE tenant_id = 'A'` vào mọi query. Điều kiện bắt buộc cần được thực thi qua chính sách hoặc giao diện được bảo vệ phù hợp.

### 8.4. View và quyền nền

Có thể dùng view hoặc tính năng policy của nền tảng để tạo giao diện. Cần hiểu nó chạy với quyền ai, có cho phép truy cập bảng nền không và engine khác có áp cùng ranh giới không.

Trong bài không đưa một câu SQL view rồi gọi đó là bảo mật đầy đủ, vì semantics quyền view, policy và catalog khác theo hệ thống. Thiết kế phải bao gồm cả quyền bảng nền, storage, export và cách truyền danh tính.

## 9. Quyền ghi, metadata và bảo trì

### 9.1. Ghi dữ liệu khác quản lý đối tượng

Một pipeline có thể cần insert/merge nhưng không cần drop bảng, đổi vị trí hoặc thay chính sách. Cần kiểm tra engine có phân biệt được những hành động đó và cấp các quyền phụ thuộc tối thiểu thực tế.

Tạo bảng có thể kéo theo quyền sở hữu hoặc quyền cấp tiếp tùy nền tảng. Quy trình triển khai cần xác định chủ sở hữu cuối cùng và quyền mặc định cho bảng mới, không để mỗi lần deploy tạo một ngoại lệ không quản lý.

### 9.2. Bảo trì có thể ảnh hưởng lịch sử

Compaction, hết hạn snapshot hoặc dọn tệp có thể cần quyền quan trọng. Một người không được đọc bảng qua BI nhưng được tự xóa toàn bộ lịch sử vẫn có thể gây mất khả năng phục hồi.

Cần giới hạn phạm vi bảo trì, retention và cơ chế gọi. Dùng danh tính workload với nhiệm vụ rõ và giữ audit về thao tác, snapshot/phạm vi và kết quả.

### 9.3. Chính sách phải bảo vệ cả metadata nhạy cảm

Đường dẫn, min/max, thống kê, tên trường, mô tả và lịch sử có thể tiết lộ thông tin. Không mặc định “chỉ metadata” thì luôn công khai được.

Các chính sách theo nhãn cần được duy trì khi tạo bảng dẫn xuất, sao chép hoặc xuất dữ liệu. Lineage giúp tìm nơi lan truyền, nhưng gắn nhãn/áp quyền vẫn phải có quy trình thực thi.

## 10. Quản lý cấp, đổi và thu hồi quyền

### 10.1. Cấp theo nhu cầu cụ thể

Mỗi cấp quyền nên xác định danh tính/nhóm, đối tượng, hành động, mục đích và người chịu trách nhiệm. Quyền tạm cần điều kiện hoặc ngày hết hạn phù hợp.

Có thể quản lý qua mã và tự động hóa triển khai để giảm sai khác giữa môi trường. Không lưu token hoặc mật khẩu trong mã chính sách hoặc manifest.

### 10.2. Thay đổi vai trò và dữ liệu

Khi một người chuyển nhóm, một workload ngừng chạy hoặc bảng đổi phân loại, cần cập nhật mapping và quyền liên quan. Kiểm tra cả những quyền được kế thừa hoặc cấp lẻ trước đó.

Nếu chính sách dựa trên thuộc tính của dữ liệu, sửa vùng hoặc tenant có thể đổi quyền người dùng nhìn thấy. Nguồn của các thuộc tính đó và quy trình sửa hồi tố phải được quản lý; không để người được ghi dữ liệu tự thay cột để vượt ranh giới ngoài nhiệm vụ được giao.

### 10.3. Thu hồi không luôn xóa mọi bản đã đọc

Thu hồi quyền ngăn các truy cập tiếp theo trong phạm vi cơ chế thực thi, nhưng có thể có phiên làm việc, token, cache, bản xuất hoặc dữ liệu dẫn xuất cần được xem xét theo chính sách.

Cần biết thời gian hiệu lực của thu hồi và thử đúng hành vi. Không hứa thu hồi tức thời trên mọi đường nếu nền tảng hoặc bản sao ngoài đường đó không có bảo đảm tương ứng.

### 10.4. Truy cập khẩn cấp

Nếu cần cơ chế khẩn cấp, xác định điều kiện, phạm vi, thời hạn, audit và cách trả quyền về trạng thái thường. Không duy trì một tài khoản dùng chung toàn quyền không có danh tính hành động chỉ vì phục vụ sự cố.

Cơ chế phải phù hợp tổ chức và có thể dùng khi sự cố thật, đồng thời không trở thành đường truy cập thường ngày không kiểm soát.

## 11. Kiểm chứng quyền bằng nhiều đường truy cập

### 11.1. Cả phép thử được phép và bị từ chối

| Thử nghiệm | Kết quả kỳ vọng theo ví dụ |
|---|---|
| A-Bắc đọc giao diện serving | Chỉ O1, tổng 80 |
| A-Toàn-vùng đọc serving | O1/O2, tổng 100 |
| A-Bắc tìm O3 qua query khác | Không được trả dữ liệu tenant B |
| Analyst đọc cột liên hệ | Không được cung cấp theo giao diện/quyền của bài |
| Analyst mở raw/bảng nền ngoài phạm vi | Bị từ chối qua những đường được kiểm soát |
| Analyst dùng đường storage trực tiếp | Không được dùng quyền rộng ngoài chính sách |
| Workload biến đổi ghi bảng được giao | Thành công trong phạm vi nhiệm vụ |
| Workload biến đổi sửa chính sách ngoài nhiệm vụ | Bị từ chối |
| Vai trò bị thu hồi | Mất quyền theo thời hạn hiệu lực đã xác định và kiểm chứng |

Một phép thử với admin không chứng minh quyền analyst đúng. Phải chạy dưới danh tính và ngữ cảnh tương ứng, trên những engine hoặc công cụ bắt buộc của sản phẩm.

### 11.2. Những đường dễ bị bỏ sót

- Query qua engine khác dùng cùng tệp.
- Time travel hoặc snapshot lịch sử.
- Export, tải kết quả và cache BI.
- View lồng, hàm hoặc tác vụ chạy dưới danh tính dịch vụ.
- Bảng trung gian, tệp tạm, log và checkpoint.
- Sao chép bảng hoặc đổi vị trí/namespace.
- Metadata và công cụ khám phá.

Không cần thử những đường không tồn tại trong kiến trúc. Nhưng các đường tồn tại phải được biết và đưa vào phạm vi bảo đảm, thay vì bị bỏ qua do không nằm trong demo chính.

### 11.3. Đổi schema và engine cần kiểm tra lại

Thêm cột có thể làm nó xuất hiện qua `SELECT *`, export hoặc view được tạo lại. Đổi tên cột có thể làm chính sách không còn áp đúng trường nếu cơ chế tham chiếu thay đổi.

Nâng engine hoặc connector có thể đổi tính năng hỗ trợ. Ma trận tương thích phải bao gồm quyền, không chỉ khả năng đọc/ghi dữ liệu.

## 12. Audit, lineage và trách nhiệm vận hành

### 12.1. Bằng chứng audit hữu ích

Có thể cần danh tính thực thi, danh tính người gọi nếu khác, hành động, đối tượng, thời điểm, quyết định cho phép/từ chối, phiên bản chính sách và mã tác vụ/query. Phạm vi và thời hạn giữ audit phải được quản lý.

Không ghi toàn bộ payload hoặc bí mật vào audit chỉ để có nhiều thông tin. Dữ liệu audit cũng cần quyền vì có thể chứa thông tin về người dùng, câu query hoặc cấu trúc hệ thống.

### 12.2. Lineage hỗ trợ phân loại đầu ra

Nếu bảng curated chứa trường nhạy cảm và tạo ra bảng serving, lineage giúp nhận diện sự lan truyền. Nhưng một tổng hợp hoặc masking có thể thay cách phân loại theo chính sách; cần người/quy trình xác nhận thay vì tự sao mọi nhãn hoặc tự bỏ mọi nhãn.

Khi có sự cố quyền, lineage hỗ trợ tìm bảng dẫn xuất và sản phẩm liên quan. Cần kết hợp audit để biết truy cập nào đã thực sự xảy ra.

### 12.3. Số đo vận hành

Theo dõi các quyền rộng ngoài kế hoạch, đối tượng không có chủ sở hữu, danh tính workload không còn dùng, lỗi thực thi chính sách, thay đổi nhãn và quyền bị từ chối bất thường. Các tín hiệu cần có hành động và người xử lý.

Một số lần từ chối tăng có thể là cấu hình sai hoặc công việc hợp lệ bị chặn, không tự chứng minh hành vi xấu. Điều tra theo ngữ cảnh thay vì suy từ số đếm đơn lẻ.

## 13. Phối hợp dbt, Spark và DataOps

Pipeline dbt có thể tạo/đổi bảng, view hoặc materialization. Cần quản lý quyền sở hữu và grant của đầu ra sau triển khai; không để thay mô hình làm mất chính sách hoặc cấp rộng hơn ngoài kế hoạch.

Spark có thể truy cập qua catalog hoặc đường dẫn. Phải cấu hình đúng danh tính và giao diện được phép, đặc biệt khi driver/executor dùng thông tin xác thực khác hoặc khi job tạo tệp trung gian.

Bộ điều phối cần gắn workload với danh tính/phạm vi phù hợp. DataOps đưa chính sách, mapping, kiểm tra và thay đổi vào quy trình phiên bản hóa. Các kiểm chứng quyền quan trọng nên được chạy khi có thay đổi liên quan, cùng các kiểm tra dữ liệu và vận hành cần thiết.

Không phải mọi quy tắc catalog đều phải sao chép thủ công vào mọi engine. Có thể dùng cơ chế quản lý tập trung hoặc giao diện tích hợp, nhưng phải chứng minh những đường bắt buộc nhận và thực thi đúng chính sách.

## 14. Bài tập thiết kế

### 14.1. Đề bài

Dùng O1/O2/O3 ở phần 8. Một nhóm triển khai có các tình trạng sau:

1. View BI chỉ lọc `region = 'Bắc'`.
2. Analyst A-Bắc vẫn được đọc storage chứa mọi tệp đơn bằng một tài khoản dùng chung.
3. Catalog gắn nhãn cột liên hệ là hạn chế nhưng chưa có chính sách hoặc giao diện loại cột.
4. Workload biến đổi dùng tài khoản cá nhân của người phát triển và được cấp quyền quản lý chính sách.
5. Một lần deploy tạo lại view; chưa thử quyền của analyst sau deploy.

Hãy:

- Tính kết quả view chỉ lọc vùng và chỉ ra phạm vi bị lộ so với nhu cầu.
- Đề xuất ranh giới thực thi cho hàng, cột và storage.
- Sửa vai trò workload theo trách nhiệm.
- Nêu ít nhất năm phép thử được phép/bị từ chối cần có.
- Nêu những bằng chứng audit và metadata quản trị cần giữ.

### 14.2. Phần tự đối chiếu

View vùng Bắc trả O1/O3, tổng 130. Nhu cầu A-Bắc chỉ có O1, tổng 80, nên O3 của tenant B nằm ngoài phạm vi.

Cần điều kiện tenant–vùng từ ngữ cảnh danh tính tin cậy hoặc giao diện được bảo vệ tương đương. Cột liên hệ phải được loại/hạn chế/mask theo chính sách đã chọn và khả năng thực thi. Quyền storage rộng phải được thu hẹp hoặc thay bằng đường truy cập có kiểm soát phù hợp; view không tự bảo vệ đường đọc tệp khác.

Nhãn catalog hỗ trợ quản trị nhưng chưa cưỡng chế. Workload nên dùng danh tính dịch vụ/workload theo nhiệm vụ, đọc/ghi đúng đầu vào/đầu ra, không tự mang quyền sửa chính sách nếu không có trách nhiệm đó.

Các phép thử có thể gồm A-Bắc chỉ thấy O1; A-Toàn-vùng thấy O1/O2; A-Bắc không đọc O3 qua đường khác; cột liên hệ không được trả; raw/storage/bảng nền bị chặn ngoài quyền; workload ghi đúng bảng nhưng không sửa chính sách; quyền vẫn đúng sau deploy và sau thu hồi. Chạy dưới danh tính thật của từng vai trò, trên các engine cần thiết.

Bằng chứng nên có chủ sở hữu, phân loại, ma trận quyền và phiên bản chính sách; danh tính thực thi, hành động, đối tượng, thời điểm và kết quả audit; mã deploy/query; các kết quả kiểm chứng. Không lưu bí mật hoặc payload nhạy cảm không cần thiết vào hồ sơ đó.

## 15. Câu hỏi tự kiểm tra

- Một catalog hiển thị nhãn nhạy cảm khác một chính sách cưỡng chế thế nào?
- Khi công cụ BI dùng chung tài khoản, chính sách theo người dùng cần giải quyết vấn đề gì?
- Vì sao quyền xem metadata cũng có thể cần giới hạn?
- Hạn chế cột và masking trả lời hai nhu cầu khác nhau như thế nào?
- Một lần thu hồi quyền cần kiểm chứng những bản sao hoặc phiên làm việc nào trong kiến trúc của bạn?
- Khi thêm engine mới, cần kiểm tra quyền ngoài những phép đọc/ghi thông thường nào?

Quản trị catalog có hiệu quả khi định danh, trách nhiệm và ranh giới thực thi cùng được thiết kế. Khi mọi đường truy cập bắt buộc được kiểm chứng, nhóm có thể cung cấp bảng dễ khám phá và sử dụng đúng phạm vi, đồng thời giữ bằng chứng cho cấp quyền, thay đổi và vận hành theo thời gian.