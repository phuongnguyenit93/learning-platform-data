# Risk propagation

Risk propagation (lan truyền rủi ro) mô tả cách một sự kiện, điểm yếu hoặc thay đổi ở một tài sản, đơn vị hay bên thứ ba có thể truyền tác động sang các thành phần khác, làm phát sinh thêm rủi ro hoặc khuếch đại hậu quả ban đầu. Trong một hệ thống có nhiều phụ thuộc, sự cố không nhất thiết dừng ở nơi nó bắt đầu. Một tài khoản bị chiếm có thể mở đường truy cập sang nhiều ứng dụng; một nhà cung cấp định danh gián đoạn có thể làm nhiều dịch vụ không đăng nhập được; một lỗi cấu hình dùng chung có thể ảnh hưởng đồng thời nhiều môi trường.

Phân tích lan truyền giúp doanh nghiệp nhìn thấy các mối liên kết giữa rủi ro riêng lẻ và bức tranh rủi ro toàn hệ thống. Thay vì chỉ hỏi “sự kiện ban đầu có thể gây thiệt hại gì?”, người đánh giá còn hỏi “sự kiện đó có thể truyền qua đâu, kích hoạt điều gì tiếp theo, thành phần nào phụ thuộc vào nó và hậu quả có thể lan đến mục tiêu nào?”. Cách nhìn này hỗ trợ nhận diện điểm tập trung, điểm lỗi đơn, chuỗi phụ thuộc và những nơi cần đặt kiểm soát để ngăn hiệu ứng dây chuyền.

Trong module **SECURITY_GOVERNANCE_RISK**, risk propagation kết nối việc nhận diện tài sản, đánh giá khả năng và tác động, khẩu vị rủi ro, xử lý rủi ro và theo dõi rủi ro còn lại. Đây là một phần quan trọng của tổng hợp rủi ro: tổ chức cần hiểu không chỉ từng rủi ro riêng lẻ mà cả cách chúng tương tác, phụ thuộc và cùng ảnh hưởng đến dịch vụ, dữ liệu, khách hàng và mục tiêu kinh doanh.

## 1. Risk propagation là gì?

Risk propagation là quá trình rủi ro hoặc tác động truyền từ một thành phần sang thành phần khác thông qua quan hệ kỹ thuật, vận hành, tổ chức, hợp đồng hoặc kinh tế. Thành phần khởi phát có thể là tài sản, dịch vụ, quy trình, con người, nhà cung cấp hoặc một sự kiện bên ngoài. Thành phần nhận tác động có thể trực tiếp phụ thuộc vào nguồn hoặc nằm ở một tầng xa hơn trong chuỗi.

Ví dụ, một nhà cung cấp dịch vụ định danh bị gián đoạn. Hệ thống đăng nhập của doanh nghiệp không xác thực được người dùng; nhân viên không truy cập được hệ thống hỗ trợ; quy trình xử lý yêu cầu khách hàng bị chậm; một số hoạt động ứng cứu cũng bị ảnh hưởng nếu công cụ quản trị dùng cùng cơ chế định danh. Sự kiện ban đầu ở nhà cung cấp đã lan sang nhiều dịch vụ và quy trình.

Lan truyền có thể làm tăng:

- số lượng tài sản, dịch vụ và đơn vị bị ảnh hưởng;
- phạm vi dữ liệu hoặc người dùng chịu tác động;
- thời gian gián đoạn và thời gian phục hồi;
- mức độ nghiêm trọng của hậu quả;
- khả năng xảy ra các sự kiện thứ cấp;
- mức phụ thuộc vào một nhà cung cấp hoặc thành phần dùng chung;
- khó khăn trong điều phối, ứng cứu và khôi phục.

Lan truyền không nhất thiết làm mọi rủi ro tăng. Một kiểm soát tốt, cơ chế cô lập hoặc phương án dự phòng có thể chặn đường truyền và giới hạn sự cố ở phạm vi ban đầu.

## 2. Phân biệt propagation, aggregation và các khái niệm liên quan

Các khái niệm này có liên hệ nhưng mô tả những góc nhìn khác nhau.

| Khái niệm | Trọng tâm | Câu hỏi chính |
|---|---|---|
| Risk propagation – Lan truyền rủi ro | Cách sự kiện hoặc tác động di chuyển qua các quan hệ phụ thuộc | Rủi ro từ một thành phần có thể truyền sang thành phần nào và bằng cơ chế gì? |
| Risk aggregation – Tổng hợp rủi ro | Bức tranh rủi ro ở cấp danh mục, đơn vị hoặc toàn doanh nghiệp | Khi xem xét nhiều rủi ro cùng lúc, mức phơi nhiễm tổng thể là gì? |
| Correlation – Tương quan | Mức độ các sự kiện hoặc biến động có xu hướng cùng xuất hiện | Các rủi ro có cùng tăng hoặc giảm do yếu tố chung không? |
| Dependency – Phụ thuộc | Một thành phần cần thành phần khác để hoạt động | Nếu thành phần cung cấp không sẵn sàng, thành phần sử dụng bị ảnh hưởng ra sao? |
| Concentration risk – Rủi ro tập trung | Nhiều hoạt động phụ thuộc vào cùng một nguồn hoặc điểm kiểm soát | Một nhà cung cấp hoặc nền tảng gặp sự cố có thể ảnh hưởng bao nhiêu dịch vụ? |
| Cascading failure – Lỗi dây chuyền | Một lỗi kích hoạt các lỗi tiếp theo theo chuỗi | Sự cố ở một nơi có thể làm thành phần khác vượt ngưỡng và tiếp tục lỗi không? |
| Contagion – Lây lan rủi ro | Tác động lan qua mạng lưới quan hệ, thường nhanh và khó kiểm soát | Sự cố ở một tổ chức hoặc đối tác có thể lan sang các tổ chức khác không? |

Propagation mô tả đường lan truyền; aggregation mô tả việc tổng hợp các mức rủi ro và tác động ở cấp cao hơn. Phân tích propagation có thể cung cấp đầu vào quan trọng cho aggregation, nhưng hai việc không thay thế nhau.

Tương quan cũng không đồng nghĩa với lan truyền. Hai hệ thống có thể cùng gặp sự cố vì một nguyên nhân chung, chẳng hạn mất điện ở một trung tâm dữ liệu, mà không có hệ thống nào gây lỗi cho hệ thống còn lại. Ngược lại, một sự cố có thể truyền trực tiếp qua quan hệ phụ thuộc ngay cả khi chưa có dữ liệu lịch sử đủ để tính tương quan.

## 3. Các thành phần của một đường lan truyền

Để phân tích propagation, cần mô tả các nút (nodes), mối liên kết (edges), sự kiện khởi phát, cơ chế truyền và hậu quả.

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Source / initiating event | Nơi hoặc sự kiện khởi phát | Nhà cung cấp định danh bị gián đoạn |
| Node | Tài sản, dịch vụ, quy trình, con người hoặc tổ chức trong mạng lưới | Cổng khách hàng, hệ thống hỗ trợ, nhân viên vận hành |
| Edge / dependency | Quan hệ kết nối hoặc phụ thuộc giữa các nút | Cổng khách hàng cần dịch vụ định danh để xác thực |
| Propagation mechanism | Cơ chế khiến tác động truyền sang nút tiếp theo | Không cấp được token, hàng đợi yêu cầu tăng, nhân viên không thể xử lý |
| Intermediate event | Sự kiện trung gian được kích hoạt | Người dùng không đăng nhập được, yêu cầu tồn đọng |
| Secondary risk | Rủi ro thứ cấp phát sinh từ tác động ban đầu | Quá hạn xử lý, sai sót thủ công, mất khả năng hỗ trợ khách hàng |
| Impact endpoint | Mục tiêu hoặc bên liên quan cuối cùng chịu hậu quả | Khách hàng, doanh thu, nghĩa vụ dịch vụ, danh tiếng |
| Control / barrier | Biện pháp ngăn, phát hiện hoặc giới hạn lan truyền | Định danh dự phòng, cache an toàn, quy trình truy cập khẩn cấp |

Một đường lan truyền có thể có nhiều nhánh. Một sự cố tại nguồn có thể đồng thời ảnh hưởng đến các ứng dụng, hệ thống giám sát, quy trình hỗ trợ và khả năng khôi phục. Cần xác định những nút dùng chung, vì chúng thường tạo ra phạm vi ảnh hưởng lớn.

### 3.1. Mô tả một kịch bản lan truyền

Một kịch bản hữu ích nên trả lời:

1. Sự kiện khởi phát là gì và xảy ra ở đâu?
2. Điều kiện nào cho phép sự kiện bắt đầu?
3. Thành phần nào nhận tác động đầu tiên?
4. Quan hệ phụ thuộc nào truyền tác động?
5. Cơ chế nào khiến thành phần tiếp theo bị ảnh hưởng?
6. Có những nhánh hoặc sự kiện thứ cấp nào?
7. Kiểm soát nào có thể ngăn hoặc làm chậm lan truyền?
8. Tác động cuối cùng đến tài sản, dịch vụ và mục tiêu nào?
9. Lan truyền có thể diễn ra nhanh đến mức nào và kéo dài bao lâu?

Không nên mô tả propagation bằng một chuỗi tên hệ thống không có quan hệ nhân quả. Cần nêu rõ vì sao nút A có thể ảnh hưởng đến nút B.

## 4. Các dạng lan truyền rủi ro thường gặp

### 4.1. Lan truyền trực tiếp qua phụ thuộc kỹ thuật

Một dịch vụ gọi API, cơ sở dữ liệu, nền tảng định danh hoặc hạ tầng mạng của dịch vụ khác. Khi thành phần cung cấp gặp sự cố, thành phần sử dụng có thể mất chức năng.

Ví dụ: hệ thống quản lý đơn hàng phụ thuộc vào cơ sở dữ liệu tập trung. Cơ sở dữ liệu không sẵn sàng khiến ứng dụng không đọc được đơn hàng, nhân viên không thể xử lý giao nhận và khách hàng không nhận được cập nhật.

### 4.2. Lan truyền theo chuỗi (cascade)

Một sự kiện làm thành phần đầu tiên lỗi, sau đó lỗi này kích hoạt lỗi tiếp theo. Chuỗi có thể tiếp tục cho đến khi bị chặn bởi một kiểm soát, giới hạn tài nguyên hoặc thành phần độc lập.

Ví dụ: dịch vụ xác thực bị chậm làm ứng dụng thử đăng nhập lại liên tục; lượng yêu cầu tăng khiến gateway quá tải; gateway quá tải làm nhiều dịch vụ khác không phản hồi; đội vận hành không truy cập được công cụ quản trị để xử lý.

### 4.3. Lan truyền qua nguyên nhân chung

Hai hoặc nhiều thành phần cùng bị ảnh hưởng bởi một nguyên nhân chung. Đây có thể là vùng điện, trung tâm dữ liệu, nhà cung cấp mạng, nền tảng đám mây, thư viện phần mềm hoặc tài khoản quản trị dùng chung.

Ví dụ: hai môi trường được cho là dự phòng nhưng cùng nằm trong một vùng hạ tầng hoặc dùng chung một dịch vụ DNS. Một sự cố tại điểm chung có thể làm cả hai môi trường mất khả năng phục vụ.

### 4.4. Lan truyền qua chuỗi cung ứng và bên thứ ba

Rủi ro có thể đi từ nhà cung cấp chính sang nhà thầu phụ, nền tảng tích hợp, khách hàng hoặc các đối tác khác. Một nhà cung cấp có quyền truy cập rộng hoặc cung cấp thành phần dùng chung có thể trở thành đường lan truyền.

Ví dụ: tài khoản hỗ trợ của nhà cung cấp bị chiếm, kẻ tấn công dùng quyền truy cập từ xa để vào môi trường khách hàng; từ đó truy cập dữ liệu hoặc triển khai mã độc trên hệ thống kết nối.

### 4.5. Lan truyền qua quan hệ tin cậy và quyền truy cập

Các kết nối được tin cậy giữa mạng, ứng dụng, tenant, tài khoản dịch vụ hoặc tổ chức có thể tạo đường di chuyển. Khi một tài khoản hoặc miền tin cậy bị xâm phạm, tác động có thể vượt khỏi hệ thống ban đầu.

Ví dụ: một tài khoản quản trị dùng chung cho nhiều môi trường bị lộ; quyền truy cập đó cho phép thay đổi cấu hình trên cả môi trường phát triển và sản xuất.

### 4.6. Lan truyền qua quy trình và con người

Sự cố kỹ thuật có thể tạo áp lực vận hành, dẫn đến thao tác thủ công, bỏ qua bước xác minh hoặc sử dụng tài khoản khẩn cấp không đúng cách. Ngược lại, một sai sót trong quy trình có thể kích hoạt sự cố kỹ thuật.

Ví dụ: hệ thống giám sát bị gián đoạn khiến nhân viên không nhận cảnh báo; nhóm vận hành chuyển sang xử lý thủ công nhưng thiếu quy trình kiểm tra kép; một thay đổi cấu hình sai làm sự cố lan rộng.

### 4.7. Lan truyền chéo giữa các loại rủi ro

Một sự kiện an ninh mạng có thể đồng thời tạo rủi ro về bí mật, toàn vẹn, sẵn sàng, quyền riêng tư, tuân thủ, tài chính và danh tiếng. Tác động ở một chiều có thể kích hoạt rủi ro ở chiều khác.

Ví dụ: dữ liệu khách hàng bị truy cập trái phép dẫn đến nghĩa vụ điều tra và thông báo, khiếu nại, chi phí pháp lý, mất niềm tin và gián đoạn hoạt động.

### 4.8. Lan truyền có độ trễ

Không phải mọi hậu quả đều xuất hiện ngay. Một tài khoản bị chiếm có thể được sử dụng để thu thập thông tin trong thời gian dài trước khi xảy ra hành vi phá hoại. Một nhà cung cấp thay đổi điều khoản hoặc mất năng lực tài chính có thể chỉ ảnh hưởng đến doanh nghiệp sau khi tồn kho, hợp đồng hoặc phương án thay thế cạn kiệt.

Phân tích cần xem xét độ trễ giữa sự kiện khởi phát và tác động cuối, vì thời gian có thể làm chậm phát hiện và khiến các chỉ số ban đầu không phản ánh mức độ nghiêm trọng đang hình thành.

### 4.9. Vòng phản hồi khuếch đại

Một tác động có thể tạo điều kiện làm tác động tiếp theo mạnh hơn, hình thành vòng phản hồi. Ví dụ, dịch vụ chậm làm người dùng thử lại nhiều lần; số lần thử lại làm hệ thống quá tải hơn; quá tải lại khiến người dùng tiếp tục thử lại. Vòng lặp có thể khiến một sự cố nhỏ trở thành sự cố diện rộng.

## 5. Các yếu tố làm tăng khả năng lan truyền

Một số đặc điểm kiến trúc và vận hành khiến sự cố dễ truyền xa hoặc khó kiểm soát:

- **Phụ thuộc chặt:** nhiều dịch vụ cần một thành phần để hoạt động.
- **Tập trung:** nhiều ứng dụng dùng chung một nhà cung cấp, vùng hạ tầng, tài khoản hoặc nền tảng.
- **Quyền quá rộng:** tài khoản, API key hoặc kết nối có thể truy cập nhiều tài sản.
- **Thiếu phân đoạn:** sự cố ở một vùng có thể di chuyển sang vùng khác.
- **Điểm lỗi đơn:** một thành phần không có phương án thay thế độc lập.
- **Khả năng thay thế thấp:** không thể chuyển sang nhà cung cấp hoặc quy trình khác trong thời gian phù hợp.
- **Kiểm soát dùng chung:** nhiều dịch vụ cùng dựa vào một công cụ giám sát hoặc cơ chế bảo vệ.
- **Khả năng quan sát thấp:** khó nhận biết tác động đã lan đến đâu.
- **Tài nguyên có giới hạn:** hàng đợi, kết nối, bộ nhớ hoặc năng lực nhân sự dễ bị quá tải.
- **Phục hồi phụ thuộc lẫn nhau:** muốn khôi phục một dịch vụ phải khôi phục một thành phần khác trước.
- **Thiếu kiểm thử liên kết:** từng thành phần được kiểm thử riêng nhưng chưa kiểm tra lỗi dây chuyền.
- **Quản trị nhà cung cấp chưa đầy đủ:** không rõ nhà thầu phụ, quyền truy cập và nghĩa vụ thông báo.

Một thành phần trung tâm trong mạng lưới phụ thuộc có thể có ảnh hưởng lớn dù bản thân nó không xử lý dữ liệu quan trọng. Vì vậy, mức độ trọng yếu cần xét cả vai trò kết nối và khả năng truyền tác động.

## 6. Mô hình hóa đường lan truyền

Mô hình hóa giúp nhóm nhìn thấy quan hệ giữa các thành phần và xác định điểm cần kiểm soát. Không nhất thiết phải dùng phần mềm chuyên dụng; sơ đồ, bảng phụ thuộc và kịch bản có cấu trúc có thể đủ cho phạm vi nhỏ.

### 6.1. Sơ đồ nút và liên kết

Trong sơ đồ, nút đại diện cho tài sản, dịch vụ, nhà cung cấp, quy trình hoặc mục tiêu. Mũi tên thể hiện hướng phụ thuộc hoặc hướng truyền tác động. Cần ghi chú ý nghĩa của mỗi liên kết, chẳng hạn dữ liệu, xác thực, mạng, quyền truy cập, hỗ trợ vận hành hoặc nghĩa vụ hợp đồng.

Ví dụ minh họa:

~~~mermaid
flowchart LR
    A[Nhà cung cấp định danh] -->|Xác thực| B[Cổng khách hàng]
    A -->|Xác thực| C[Hệ thống hỗ trợ]
    A -->|Đăng nhập quản trị| D[Công cụ vận hành]
    B -->|Yêu cầu dịch vụ| E[Hệ thống đơn hàng]
    C -->|Xử lý yêu cầu| F[Quy trình chăm sóc khách hàng]
    D -->|Giám sát và khôi phục| G[Đội ứng cứu]
    E -->|Trạng thái đơn| F
~~~

Nếu nhà cung cấp định danh bị gián đoạn, nhiều nhánh có thể bị ảnh hưởng cùng lúc. Nếu công cụ vận hành cũng phụ thuộc cùng nhà cung cấp, đội ứng cứu có thể mất một kênh truy cập quan trọng trong chính sự cố đó.

### 6.2. Bảng phụ thuộc

| Thành phần cung cấp | Thành phần phụ thuộc | Loại phụ thuộc | Hậu quả khi mất thành phần cung cấp |
|---|---|---|---|
| Nền tảng định danh | Cổng khách hàng | Xác thực | Khách hàng không đăng nhập được |
| Nền tảng định danh | Công cụ vận hành | Đăng nhập quản trị | Nhân viên khó điều tra và khôi phục |
| Dịch vụ DNS | Nhiều ứng dụng | Phân giải tên | Ứng dụng không tìm được dịch vụ đích |
| Nhà cung cấp đám mây | Hệ thống đơn hàng | Hạ tầng tính toán/lưu trữ | Gián đoạn xử lý đơn hàng |
| Nhà cung cấp viễn thông | Trung tâm hỗ trợ | Kết nối | Nhân viên không liên lạc được với khách hàng |

Bảng cần được cập nhật theo thay đổi kiến trúc và hợp đồng. Phụ thuộc không chỉ là kết nối kỹ thuật; nó còn có thể là nhân sự chủ chốt, quy trình phê duyệt, dữ liệu, giấy phép hoặc dịch vụ hỗ trợ.

### 6.3. Mô tả liên kết có ý nghĩa

Mỗi liên kết nên có các thuộc tính:

- hướng phụ thuộc hoặc hướng truyền tác động;
- loại quan hệ;
- điều kiện để tác động truyền qua;
- mức độ quan trọng;
- thời gian chịu đựng khi mất phụ thuộc;
- phương án thay thế;
- kiểm soát ngăn hoặc giới hạn lan truyền;
- chủ sở hữu thông tin.

Không nên vẽ mọi kết nối kỹ thuật thành một mũi tên có cùng ý nghĩa. Một kết nối chỉ đọc dữ liệu khác với quyền quản trị có thể thay đổi cấu hình; một dịch vụ có cache và chế độ dự phòng khác với dịch vụ dừng hoàn toàn khi nguồn phụ thuộc mất.

## 7. Quy trình phân tích risk propagation

Một quy trình thực tế có thể gồm chín bước:

~~~mermaid
flowchart TD
    A[Chọn rủi ro hoặc dịch vụ trọng yếu] --> B[Xác định sự kiện khởi phát]
    B --> C[Lập bản đồ tài sản và phụ thuộc]
    C --> D[Xác định cơ chế truyền và nhánh thứ cấp]
    D --> E[Đánh giá điểm khuếch đại và điểm chặn]
    E --> F[Xây dựng kịch bản lan truyền]
    F --> G[Đánh giá tác động và rủi ro tổng hợp]
    G --> H[Chọn kiểm soát và phương án phục hồi]
    H --> I[Theo dõi chỉ số và cập nhật mô hình]
    I --> C
~~~

### Bước 1. Chọn phạm vi phân tích

Chọn một dịch vụ trọng yếu, tài sản quan trọng, nhà cung cấp hoặc kịch bản có khả năng ảnh hưởng nhiều đơn vị. Xác định mục tiêu của phân tích: hiểu điểm lỗi đơn, đánh giá rủi ro bên thứ ba, chuẩn bị ứng cứu, thiết kế dự phòng hay hỗ trợ quyết định đầu tư.

### Bước 2. Xác định sự kiện khởi phát

Mô tả sự kiện và điều kiện khởi phát, chẳng hạn tài khoản quản trị bị chiếm, nhà cung cấp ngừng dịch vụ, lỗi cấu hình, mất kết nối, mã độc hoặc sai lệch dữ liệu. Phân biệt sự kiện khởi phát với hậu quả cuối.

### Bước 3. Lập bản đồ tài sản và phụ thuộc

Xác định hệ thống, dữ liệu, dịch vụ, quy trình, đơn vị, nhà cung cấp và con người có liên quan. Thu thập sơ đồ kiến trúc, luồng dữ liệu, hợp đồng, danh mục tài sản, quan hệ định danh và kế hoạch phục hồi.

### Bước 4. Xác định cơ chế truyền

Với từng liên kết, mô tả vì sao sự kiện ở nút trước có thể ảnh hưởng đến nút sau. Xem xét luồng xác thực, dữ liệu, quyền truy cập, kết nối, tài nguyên, quy trình và nghĩa vụ.

### Bước 5. Tìm điểm khuếch đại và điểm chặn

Xác định thành phần dùng chung, điểm lỗi đơn, quyền rộng, vòng phản hồi, hàng đợi dễ quá tải và nơi thiếu khả năng quan sát. Đồng thời nhận diện phân đoạn, giới hạn tài nguyên, dự phòng, quy trình thủ công và kiểm soát có thể chặn lan truyền.

### Bước 6. Xây dựng kịch bản lan truyền

Viết một hoặc nhiều kịch bản theo thứ tự thời gian. Ghi điều kiện, nút bị ảnh hưởng, thời gian lan truyền, nhánh phụ, điều kiện dừng và các giả định. Không chỉ xây dựng kịch bản xấu nhất; cần có kịch bản cơ sở và kịch bản bất lợi hợp lý.

### Bước 7. Đánh giá tác động và rủi ro tổng hợp

Đánh giá tác động đến bí mật, toàn vẹn, sẵn sàng, khách hàng, tài chính, nghĩa vụ, danh tiếng và khả năng phục hồi. Xác định mức độ tập trung, số dịch vụ bị ảnh hưởng và liệu các rủi ro có chung nguyên nhân hay không. Tránh cộng điểm hoặc cộng tổn thất nhiều lần cho cùng một hậu quả.

### Bước 8. Chọn kiểm soát và phương án phục hồi

Xem xét kiểm soát tại nguồn, trên đường truyền và tại thành phần nhận. Bổ sung phân đoạn, quyền tối thiểu, giới hạn tài nguyên, dự phòng độc lập, giám sát liên dịch vụ, quy trình khẩn cấp hoặc phương án thoát nhà cung cấp.

### Bước 9. Theo dõi và cập nhật

Giao chủ sở hữu cho các phụ thuộc trọng yếu, theo dõi chỉ số cảnh báo, kiểm thử kịch bản và cập nhật bản đồ khi kiến trúc hoặc nhà cung cấp thay đổi.

## 8. Phân tích mức độ lan truyền và mức độ quan trọng của nút

Không phải mọi nút trong mạng lưới đều có ảnh hưởng như nhau. Một thành phần có thể có mức rủi ro riêng thấp nhưng lại là điểm kết nối của nhiều dịch vụ. Nếu thành phần đó gặp sự cố, tác động có thể lan rộng.

### 8.1. Số lượng phụ thuộc

Đếm số thành phần phụ thuộc trực tiếp hoặc gián tiếp vào một nút. Nhiều phụ thuộc có thể báo hiệu mức ảnh hưởng rộng, nhưng cần xem mức độ quan trọng và khả năng thay thế của từng phụ thuộc.

### 8.2. Độ trung tâm và vai trò kết nối

Trong phân tích mạng, centrality mô tả một số cách một nút giữ vị trí quan trọng trong mạng lưới. Ví dụ, nút có nhiều kết nối trực tiếp có thể là điểm tập trung; nút nằm trên nhiều đường đi giữa các nhóm có thể là cầu nối. Đây là chỉ báo để điều tra thêm, không phải thước đo rủi ro tự động.

### 8.3. Độ sâu của chuỗi

Một sự kiện có thể lan qua nhiều tầng: nhà cung cấp → nền tảng dùng chung → ứng dụng → quy trình → khách hàng. Chuỗi càng dài, càng có nhiều cơ hội để kiểm soát chặn tác động, nhưng cũng có thể xuất hiện nhiều hậu quả thứ cấp và độ trễ.

### 8.4. Khả năng thay thế

Một phụ thuộc có thể quan trọng nhưng ít nguy hiểm hơn nếu có phương án thay thế đã kiểm thử và có thể kích hoạt trong thời gian phù hợp. Cần phân biệt “có hợp đồng dự phòng” với “đã chứng minh có thể chuyển đổi”.

### 8.5. Tốc độ lan truyền và thời gian phản ứng

Nếu tác động truyền nhanh hơn thời gian phát hiện và phản ứng, khả năng giới hạn sự cố sẽ thấp. Ví dụ, mã độc có thể di chuyển ngang trong mạng nhanh hơn thời gian nhóm vận hành nhận cảnh báo. Doanh nghiệp cần hiểu thời gian phát hiện, cô lập, quyết định và khôi phục ở từng tầng.

### 8.6. Phạm vi ảnh hưởng chung

Nhiều dịch vụ có thể dùng chung một thành phần hoặc cùng chịu một nguyên nhân bên ngoài. Cần xác định số dịch vụ, khách hàng, địa điểm và mục tiêu có thể bị ảnh hưởng đồng thời. Đây là yếu tố quan trọng khi đánh giá rủi ro tập trung.

## 9. Phân biệt đường lan truyền và tương quan

Hai rủi ro có thể cùng xuất hiện vì một nguyên nhân chung mà không truyền tác động cho nhau. Ví dụ, mất điện có thể đồng thời ảnh hưởng hệ thống mạng và máy chủ tại cùng địa điểm. Đây là rủi ro nguyên nhân chung.

Ngược lại, một hệ thống có thể làm hệ thống khác lỗi thông qua quan hệ phụ thuộc. Ví dụ, dịch vụ xác thực phản hồi chậm làm ứng dụng gửi lại yêu cầu liên tục, gây quá tải gateway. Đây là đường lan truyền có cơ chế nhân quả.

| Dấu hiệu | Lan truyền | Tương quan/nguyên nhân chung |
|---|---|---|
| Quan hệ | Có đường truyền hoặc cơ chế kích hoạt giữa các nút | Có thể cùng chịu một yếu tố nhưng không tác động trực tiếp lẫn nhau |
| Trình tự | Thường có thứ tự hoặc điều kiện kích hoạt | Có thể xảy ra gần như đồng thời |
| Bằng chứng cần tìm | Luồng phụ thuộc, quyền, dữ liệu, tài nguyên hoặc chuỗi sự kiện | Yếu tố chung, phạm vi địa lý, nhà cung cấp hoặc điều kiện môi trường |
| Kiểm soát | Chặn đường truyền, cô lập, giới hạn quyền, dự phòng | Đa dạng hóa nguồn, phân tán địa lý, giảm phụ thuộc chung |

Trong thực tế, một kịch bản có thể kết hợp cả hai. Một nhà cung cấp chung có thể là nguyên nhân chung cho nhiều dịch vụ, sau đó lỗi ở một dịch vụ lại lan truyền sang quy trình khác. Cần mô tả riêng từng cơ chế để tránh nhầm lẫn.

## 10. Đánh giá và kiểm soát điểm khuếch đại

Điểm khuếch đại là thành phần hoặc điều kiện khiến tác động lan rộng hơn, nhanh hơn hoặc nghiêm trọng hơn. Các biện pháp nên được đặt ở nhiều tầng.

### 10.1. Kiểm soát tại nguồn

- bảo vệ tài khoản đặc quyền và thông tin xác thực;
- quản lý lỗ hổng và thay đổi cấu hình;
- kiểm soát truy cập của nhà cung cấp;
- giám sát hành vi bất thường;
- xác minh tính toàn vẹn của phần mềm và bản cập nhật;
- tăng độ tin cậy của thành phần khởi phát trọng yếu.

### 10.2. Kiểm soát trên đường truyền

- phân đoạn mạng và tách vùng quản trị;
- quyền tối thiểu và giới hạn phạm vi token/API key;
- giới hạn tốc độ, timeout, retry và circuit breaker;
- xác thực giữa dịch vụ và kiểm soát luồng dữ liệu;
- lọc, kiểm tra và giới hạn kết nối bên thứ ba;
- giới hạn tài nguyên để lỗi không chiếm hết năng lực dùng chung.

### 10.3. Kiểm soát tại thành phần nhận

- xác minh đầu vào và tính toàn vẹn;
- xử lý an toàn khi dịch vụ phụ thuộc không sẵn sàng;
- chế độ hoạt động suy giảm có kiểm soát;
- hàng đợi và cơ chế phát lại có giới hạn;
- cảnh báo khi phụ thuộc vượt ngưỡng;
- quy trình thủ công có kiểm tra kép cho hoạt động trọng yếu.

### 10.4. Kiểm soát phục hồi

- dự phòng độc lập về vùng, mạng, định danh và nguồn điện;
- sao lưu tách biệt và kiểm thử phục hồi;
- phương án thay thế nhà cung cấp;
- runbook cô lập và khôi phục theo thứ tự ưu tiên;
- diễn tập sự cố liên dịch vụ;
- kênh liên lạc và quyền truy cập khẩn cấp độc lập.

Một dự phòng chỉ thực sự độc lập nếu không cùng chịu một nguyên nhân lỗi. Hai hệ thống đặt ở hai máy chủ nhưng cùng vùng, cùng tài khoản quản trị và cùng nền tảng định danh có thể vẫn thất bại đồng thời.

## 11. Phân tích kịch bản dây chuyền

Phân tích kịch bản giúp kiểm tra cách sự cố có thể diễn biến qua thời gian và nơi nào có thể chặn. Có thể dùng bảng sự kiện:

| Thời điểm | Sự kiện | Thành phần bị ảnh hưởng | Cơ chế truyền | Cơ hội kiểm soát |
|---|---|---|---|---|
| T0 | Nhà cung cấp định danh gián đoạn | Dịch vụ xác thực | Không cấp được token | Chuyển sang phương án định danh dự phòng |
| T1 | Ứng dụng không xác thực được người dùng | Cổng khách hàng, hệ thống hỗ trợ | Phụ thuộc trực tiếp | Chế độ hoạt động suy giảm, thông báo trạng thái |
| T2 | Yêu cầu hỗ trợ tồn đọng | Quy trình chăm sóc khách hàng | Tác động vận hành thứ cấp | Hàng đợi dự phòng và điều phối ưu tiên |
| T3 | Nhân viên không truy cập được công cụ quản trị | Đội vận hành | Công cụ dùng cùng định danh | Tài khoản khẩn cấp được kiểm soát độc lập |
| T4 | Thời gian khôi phục kéo dài | Khách hàng và dịch vụ | Nhiều phụ thuộc cùng bị ảnh hưởng | Runbook liên dịch vụ, liên lạc ngoài băng |

Bảng không dự đoán chính xác mọi diễn biến. Nó giúp nhóm xác định điều kiện, thứ tự, thời gian và điểm can thiệp. Trong workshop, có thể thay đổi một giả định để kiểm tra hệ thống sẽ phản ứng ra sao.

## 12. Liên kết propagation với tổng hợp rủi ro

Khi tổng hợp nhiều rủi ro, doanh nghiệp cần xem xét các đường lan truyền và quan hệ phụ thuộc để tránh đánh giá thấp hoặc tính trùng tác động.

### 12.1. Không cộng cơ học điểm rủi ro

Điểm likelihood và impact thường là thang thứ bậc. Cộng các điểm của nhiều rủi ro không tự động tạo ra mức rủi ro tổng thể có ý nghĩa. Nếu nhiều rủi ro cùng phụ thuộc vào một thành phần, có thể tồn tại một kịch bản chung thay vì nhiều sự kiện độc lập.

Ví dụ, sự cố nhà cung cấp định danh có thể được ghi nhận trong các risk record của cổng khách hàng, công cụ vận hành và hệ thống hỗ trợ. Khi tổng hợp, không nên coi đó là ba sự cố độc lập nếu cả ba cùng xuất phát từ một nguyên nhân. Cần thể hiện một kịch bản nguyên nhân chung với nhiều hậu quả.

### 12.2. Tránh tính trùng tổn thất

Một sự cố có thể tạo nhiều hậu quả liên quan. Ví dụ, gián đoạn dịch vụ làm mất doanh thu, phát sinh chi phí khôi phục và gây vi phạm SLA. Nếu cùng một khoản tổn thất đã bao gồm trong chi phí gián đoạn hoặc khoản bồi thường, cần tránh cộng lại lần nữa.

Nên xác định:

- sự kiện khởi phát và các hậu quả riêng;
- hậu quả nào là thành phần của hậu quả khác;
- khoản chi phí nào đã bao gồm trong ước lượng;
- các rủi ro nào cùng chia sẻ một nguồn;
- kịch bản nào có thể xảy ra đồng thời;
- thời gian và phạm vi bị ảnh hưởng.

### 12.3. Tổng hợp theo mục tiêu và dịch vụ

Ngoài phân loại theo nhóm rủi ro, nên tổng hợp theo dịch vụ trọng yếu, khách hàng, quy trình, vùng địa lý và nhà cung cấp. Một báo cáo theo nhóm “an ninh mạng” có thể bỏ sót việc nhiều rủi ro khác loại cùng đe dọa một dịch vụ duy nhất.

### 12.4. Xem xét rủi ro tập trung và tương quan

Nếu nhiều dịch vụ dùng chung một nhà cung cấp hoặc một nền tảng, mức rủi ro tổng thể có thể cao hơn cách nhìn từng dịch vụ riêng lẻ. Cần xem xét sự kiện chung, phạm vi ảnh hưởng đồng thời, khả năng thay thế và mức độ độc lập của dự phòng.

## 13. Chỉ số theo dõi lan truyền

Các chỉ số nên phản ánh mức phụ thuộc, mức tập trung, khả năng quan sát và khả năng giới hạn sự cố.

| Nhóm chỉ số | Ví dụ | Ý nghĩa |
|---|---|---|
| Phụ thuộc | Số dịch vụ trọng yếu phụ thuộc vào một thành phần | Nhận diện điểm tập trung |
| Nhà cung cấp | Tỷ lệ dịch vụ trọng yếu dùng chung một nhà cung cấp hoặc vùng | Đo mức phụ thuộc chung |
| Quyền truy cập | Số tài khoản/API key có quyền trên nhiều hệ thống | Nhận diện đường lan truyền qua quyền |
| Phân đoạn | Tỷ lệ vùng/hệ thống có ranh giới và kiểm soát được kiểm thử | Đo khả năng giới hạn di chuyển |
| Dự phòng | Tỷ lệ phụ thuộc trọng yếu có phương án thay thế đã diễn tập | Đo khả năng chịu lỗi |
| Phát hiện | Thời gian phát hiện tác động ở thành phần phụ thuộc | Đánh giá khả năng quan sát |
| Cô lập | Thời gian từ phát hiện đến cô lập đường lan truyền | Đo khả năng ngăn khuếch đại |
| Phục hồi | Thời gian khôi phục các dịch vụ phụ thuộc theo thứ tự ưu tiên | Đo khả năng phục hồi toàn chuỗi |
| Sự cố liên kết | Số sự cố ảnh hưởng đồng thời nhiều dịch vụ | Nhận diện xu hướng lan truyền |
| Kiểm thử | Tỷ lệ kịch bản liên dịch vụ được diễn tập đạt yêu cầu | Đánh giá năng lực xử lý dây chuyền |

Chỉ số cần có định nghĩa, nguồn dữ liệu, chủ sở hữu, tần suất và ngưỡng hành động. Không nên chỉ đếm số kết nối; cần phân biệt kết nối quan trọng, kết nối có quyền ghi/quản trị và kết nối có phương án thay thế.

## 14. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm trong phân tích propagation |
|---|---|
| Chủ sở hữu dịch vụ | Xác định dịch vụ trọng yếu, mức chịu đựng gián đoạn và các phụ thuộc |
| Chủ sở hữu tài sản/hệ thống | Cung cấp kiến trúc, luồng dữ liệu, quyền và điều kiện vận hành |
| CISO/an toàn thông tin | Đánh giá đường lan truyền qua mối đe dọa, quyền truy cập và kiểm soát bảo mật |
| Kiến trúc sư/đội nền tảng | Xác định phụ thuộc kỹ thuật, điểm lỗi đơn và khả năng cô lập |
| Quản trị rủi ro | Tổng hợp kịch bản, kiểm tra liên kết và đánh giá mức phơi nhiễm toàn danh mục |
| Quản lý nhà cung cấp | Cung cấp thông tin chuỗi cung ứng, nhà thầu phụ và phương án thoát |
| Vận hành/ứng cứu sự cố | Xây dựng runbook, chỉ số, diễn tập và cơ chế điều phối |
| Pháp chế/tuân thủ | Làm rõ nghĩa vụ thông báo, hợp đồng và trách nhiệm liên quan |
| Ban điều hành | Quyết định nguồn lực, mức chấp nhận và ưu tiên xử lý rủi ro tập trung |

Không một nhóm đơn lẻ nào thường nắm đầy đủ mọi phụ thuộc. Phân tích cần có sự tham gia của các chủ sở hữu dịch vụ, kỹ thuật, nghiệp vụ, nhà cung cấp và quản trị rủi ro.

## 15. Ví dụ: sự cố nhà cung cấp định danh lan truyền đến dịch vụ khách hàng

Một doanh nghiệp cung cấp cổng dịch vụ trực tuyến. Khách hàng và nhân viên đều dùng nền tảng định danh của một nhà cung cấp bên ngoài. Công cụ quản trị, hệ thống hỗ trợ và một số quy trình khôi phục cũng sử dụng cùng nền tảng này.

### 15.1. Sự kiện khởi phát

Nhà cung cấp định danh gặp lỗi diện rộng, không cấp token mới và phản hồi chậm. Một số phiên đã đăng nhập vẫn hoạt động trong thời gian ngắn, nhưng người dùng mới và nhân viên cần đăng nhập lại không thể truy cập.

### 15.2. Đường lan truyền

~~~mermaid
flowchart TD
    A[Nhà cung cấp định danh gián đoạn] --> B[Khách hàng không đăng nhập được]
    A --> C[Nhân viên hỗ trợ không đăng nhập được]
    A --> D[Đội vận hành khó truy cập công cụ quản trị]
    B --> E[Yêu cầu dịch vụ và giao dịch bị trì hoãn]
    C --> F[Hàng đợi chăm sóc khách hàng tăng]
    D --> G[Điều tra và khôi phục chậm]
    E --> H[Ảnh hưởng SLA và trải nghiệm khách hàng]
    F --> H
    G --> I[Thời gian gián đoạn kéo dài]
    I --> H
~~~

### 15.3. Rủi ro thứ cấp

- khách hàng không truy cập được dịch vụ;
- nhân viên không xử lý được yêu cầu;
- đội vận hành khó truy cập công cụ quản trị;
- hàng đợi và khối lượng công việc tăng;
- nhân viên có thể chuyển sang thao tác thủ công, làm tăng nguy cơ sai sót;
- thời gian gián đoạn kéo dài có thể ảnh hưởng cam kết dịch vụ và niềm tin.

### 15.4. Điểm khuếch đại

Điểm tập trung là việc nhiều nhóm người dùng và công cụ quản trị cùng phụ thuộc một nhà cung cấp định danh. Nếu kênh truy cập khẩn cấp cũng dùng cùng nền tảng, đội ứng cứu có thể mất khả năng quản trị trong sự cố.

### 15.5. Biện pháp giảm lan truyền

- thiết kế cơ chế truy cập khẩn cấp độc lập, có kiểm soát và ghi nhật ký;
- đánh giá khả năng chuyển sang nhà cung cấp hoặc phương án định danh dự phòng;
- xác định chức năng nào có thể tiếp tục hoạt động với phiên hợp lệ hoặc chế độ suy giảm;
- giới hạn retry và sử dụng circuit breaker để tránh khuếch đại tải;
- xây dựng kênh thông báo và điều phối ngoài hệ thống bị ảnh hưởng;
- diễn tập tình huống nhà cung cấp định danh mất khả dụng;
- theo dõi phụ thuộc chung giữa dịch vụ khách hàng và công cụ vận hành.

### 15.6. Bằng chứng xác minh

Doanh nghiệp cần kiểm tra thời gian chuyển sang phương án dự phòng, phạm vi dịch vụ duy trì được, quyền truy cập khẩn cấp có được sử dụng đúng quy trình không, nhật ký có đầy đủ không và thời gian phục hồi thực tế có đạt mục tiêu không. Chỉ ghi nhận “đã có tài khoản khẩn cấp” không đủ chứng minh khả năng ứng phó.

## 16. Ví dụ: lây lan qua tài khoản nhà cung cấp

Một nhà cung cấp dịch vụ hỗ trợ phần mềm có tài khoản truy cập từ xa vào nhiều môi trường khách hàng. Một nhân viên nhà cung cấp bị lừa lấy thông tin xác thực. Kẻ tấn công sử dụng tài khoản để truy cập cổng hỗ trợ, sau đó tìm cách di chuyển sang môi trường của khách hàng.

Phân tích cần xem xét:

- tài khoản nhà cung cấp có MFA chống lừa đảo không;
- quyền có giới hạn theo khách hàng và theo thời gian không;
- có phê duyệt trước mỗi phiên truy cập không;
- phiên hỗ trợ có được ghi lại và giám sát không;
- kết nối có bị phân đoạn khỏi môi trường sản xuất không;
- nhà cung cấp có thể truy cập nhiều khách hàng bằng một tài khoản không;
- có quy trình khóa đồng loạt quyền khi phát hiện sự cố không;
- thông báo sự cố và phối hợp điều tra được quy định thế nào.

Một kiểm soát tại nguồn như bảo vệ tài khoản có thể giảm khả năng bị chiếm. Kiểm soát trên đường truyền như phân đoạn và quyền tối thiểu có thể giới hạn phạm vi. Kiểm soát tại thành phần nhận như giám sát, chặn hành vi bất thường và xác minh thay đổi có thể phát hiện hoặc ngăn tác động. Kết hợp nhiều lớp giúp tránh phụ thuộc vào một hàng rào duy nhất.

## 17. Diễn tập và kiểm thử khả năng giới hạn lan truyền

Sơ đồ phụ thuộc chỉ phản ánh thiết kế hoặc hiểu biết hiện tại. Diễn tập giúp xác minh các giả định trong thực tế.

Một chương trình kiểm thử có thể bao gồm:

- tabletop exercise cho sự cố nhà cung cấp hoặc nền tảng dùng chung;
- kiểm thử failover và chuyển đổi dự phòng;
- diễn tập cô lập vùng mạng hoặc tài khoản bị xâm phạm;
- kiểm thử khôi phục dịch vụ theo thứ tự phụ thuộc;
- mô phỏng mất công cụ giám sát hoặc định danh;
- kiểm tra khả năng liên lạc ngoài băng;
- kiểm thử quyền truy cập khẩn cấp và quy trình thu hồi;
- diễn tập phối hợp với nhà cung cấp và nhà thầu phụ.

Sau mỗi lần kiểm thử, ghi nhận thời gian phát hiện, thời gian cô lập, số thành phần bị ảnh hưởng, mức độ hoàn thành mục tiêu phục hồi, điểm nghẽn và hành động cải tiến. Nếu kết quả khác sơ đồ, cập nhật bản đồ phụ thuộc và đánh giá rủi ro.

## 18. Quản trị bản đồ phụ thuộc và thông tin propagation

Thông tin phụ thuộc thay đổi khi doanh nghiệp thêm ứng dụng, chuyển vùng hạ tầng, thay nhà cung cấp, thay đổi quyền hoặc tái cấu trúc quy trình. Bản đồ lan truyền cần có chủ sở hữu và cơ chế cập nhật.

Hồ sơ nên lưu:

- mã và tên dịch vụ/tài sản;
- chủ sở hữu và mức độ trọng yếu;
- thành phần cung cấp và thành phần phụ thuộc;
- loại phụ thuộc và hướng truyền;
- nhà cung cấp và nhà thầu phụ liên quan;
- quyền, luồng dữ liệu và kết nối;
- điểm lỗi đơn và thành phần dùng chung;
- phương án thay thế và bằng chứng diễn tập;
- kịch bản lan truyền và tác động;
- kiểm soát tại nguồn, đường truyền và thành phần nhận;
- chỉ số, ngưỡng, chủ sở hữu và ngày rà soát.

Nên cập nhật khi có thay đổi kiến trúc, mua sắm, hợp đồng, quyền truy cập, dịch vụ mới, sự cố, kiểm thử hoặc phát hiện kiểm toán. Bản đồ không có chủ sở hữu hoặc không phản ánh cấu hình thực tế có thể gây cảm giác an toàn sai.

## 19. Những sai lầm thường gặp

- **Chỉ đánh giá từng tài sản riêng lẻ:** bỏ qua các quan hệ phụ thuộc. Cần lập bản đồ dịch vụ và chuỗi cung ứng.
- **Coi mọi kết nối là như nhau:** không phân biệt luồng dữ liệu, quyền quản trị và phụ thuộc thời gian thực. Cần mô tả loại và mức quan trọng của liên kết.
- **Nhầm tương quan với lan truyền:** suy ra quan hệ nhân quả chỉ vì hai sự cố xảy ra cùng lúc. Cần xác định cơ chế hoặc nguyên nhân chung.
- **Bỏ qua nhà thầu phụ:** chỉ đánh giá nhà cung cấp trực tiếp. Cần hiểu chuỗi phụ thuộc và trách nhiệm thông báo.
- **Không xem xét công cụ ứng cứu:** công cụ quản trị, định danh hoặc liên lạc có thể cùng bị ảnh hưởng trong sự cố. Cần có phương án độc lập.
- **Coi dự phòng là độc lập:** hai môi trường dùng chung vùng, tài khoản hoặc nền tảng nên vẫn lỗi đồng thời. Cần kiểm tra nguyên nhân chung.
- **Chỉ mô hình hóa kịch bản xấu nhất:** bỏ qua kịch bản phổ biến và điểm kiểm soát thực tế. Cần xây nhiều kịch bản hợp lý.
- **Cộng cơ học điểm rủi ro:** làm sai lệch mức tổng hợp và tính trùng hậu quả. Cần tổng hợp theo kịch bản, phụ thuộc và mục tiêu.
- **Không xác định độ trễ:** chỉ theo dõi sự cố tức thời, bỏ qua hậu quả xuất hiện sau. Cần xem chuỗi thời gian.
- **Không diễn tập:** giả định phương án dự phòng hoạt động mà chưa kiểm thử. Cần xác minh bằng bằng chứng.
- **Không cập nhật bản đồ:** kiến trúc thay đổi nhưng phân tích dùng dữ liệu cũ. Cần chủ sở hữu và trigger rà soát.

## 20. Câu hỏi kiểm tra chất lượng phân tích risk propagation

Trước khi sử dụng kết quả để quyết định, nhóm đánh giá có thể kiểm tra:

1. Sự kiện khởi phát và phạm vi phân tích đã rõ chưa?
2. Các nút, tài sản, dịch vụ, quy trình và nhà cung cấp liên quan đã được nhận diện chưa?
3. Mỗi liên kết có cơ chế phụ thuộc hoặc truyền tác động cụ thể không?
4. Đã xem xét nguyên nhân chung, điểm lỗi đơn và thành phần dùng chung chưa?
5. Các nhánh thứ cấp, vòng phản hồi và tác động có độ trễ đã được xem xét chưa?
6. Đã phân biệt lan truyền với tương quan chưa?
7. Các điểm khuếch đại và điểm có thể chặn lan truyền đã được xác định chưa?
8. Phương án dự phòng có độc lập và đã được kiểm thử không?
9. Tác động đến khách hàng, dịch vụ, dữ liệu, nghĩa vụ và danh tiếng đã được đánh giá chưa?
10. Khi tổng hợp, đã tránh cộng cơ học điểm và tính trùng tổn thất chưa?
11. Có chỉ số, ngưỡng, chủ sở hữu và quy trình escalation không?
12. Bản đồ phụ thuộc có chủ sở hữu, bằng chứng và lịch cập nhật không?

Nếu chưa hiểu rõ cơ chế truyền qua một liên kết trọng yếu, cần thu thập thêm thông tin hoặc kiểm thử trước khi kết luận về mức độ lan truyền.

## Kết luận

Risk propagation giúp doanh nghiệp hiểu cách một sự kiện hoặc điểm yếu có thể truyền qua quan hệ phụ thuộc, kích hoạt rủi ro thứ cấp và khuếch đại tác động đến nhiều dịch vụ hoặc mục tiêu. Phân tích cần mô tả sự kiện khởi phát, các nút, liên kết, cơ chế truyền, điểm khuếch đại, điểm chặn và hậu quả theo thời gian. Khi kết hợp bản đồ phụ thuộc, kịch bản, kiểm soát nhiều lớp, chỉ số giám sát và diễn tập, tổ chức có thể giảm nguy cơ lỗi dây chuyền, nhận diện rủi ro tập trung và tổng hợp rủi ro ở cấp doanh nghiệp chính xác hơn.
