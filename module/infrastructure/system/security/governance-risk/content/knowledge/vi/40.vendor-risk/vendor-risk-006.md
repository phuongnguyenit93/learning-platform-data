# Vendor concentration

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích rủi ro tập trung nhà cung cấp và phân biệt nó với rủi ro của từng nhà cung cấp riêng lẻ.
- Nhận diện tập trung theo chi tiêu, dịch vụ, dữ liệu, công nghệ, địa điểm, nhà thầu phụ và điểm phụ thuộc chung.
- Lập bản đồ các phụ thuộc trực tiếp và gián tiếp để tìm điểm lỗi đơn (single point of failure).
- Đánh giá tác động khi một nhà cung cấp hoặc một thành phần dùng chung gặp sự cố.
- Lựa chọn phương pháp định tính, bán định lượng và định lượng để đo lường mức tập trung.
- Thiết kế biện pháp giảm tập trung, phương án thay thế và kế hoạch thoát dịch vụ có thể kiểm chứng.
- Theo dõi chỉ số, ngưỡng cảnh báo và rủi ro còn lại trong suốt vòng đời quan hệ nhà cung cấp.

## 1. Vendor concentration là gì?

**Vendor concentration** (rủi ro tập trung nhà cung cấp) là tình trạng tổ chức phụ thuộc đáng kể vào một nhà cung cấp, một nhóm nhà cung cấp có liên hệ hoặc một thành phần chung trong chuỗi cung ứng để duy trì hoạt động, xử lý dữ liệu hay cung cấp dịch vụ trọng yếu. Khi yếu tố tập trung đó gặp sự cố, thay đổi bất lợi, bị tấn công, mất khả năng tài chính hoặc ngừng cung cấp dịch vụ, nhiều hoạt động của tổ chức có thể bị ảnh hưởng đồng thời.

Rủi ro tập trung không chỉ xuất hiện khi phần lớn ngân sách mua sắm dành cho một nhà cung cấp. Tổ chức có thể chi tiêu cho nhiều nhà cung cấp khác nhau nhưng tất cả cùng dựa trên một nền tảng đám mây, một mạng truyền dẫn, một dịch vụ định danh, một nhà thầu phụ hoặc một khu vực địa lý. Ngược lại, một nhà cung cấp có giá trị hợp đồng nhỏ vẫn có thể tạo ra mức tập trung rất cao nếu họ là nguồn duy nhất cung cấp thành phần thiết yếu và không có phương án thay thế khả thi.

Ví dụ, một doanh nghiệp sử dụng ba nhà cung cấp SaaS cho quản lý đơn hàng, chăm sóc khách hàng và phân tích dữ liệu. Nhìn trên hợp đồng, doanh nghiệp có vẻ đã phân tán quan hệ. Tuy nhiên, cả ba dịch vụ đều chạy trên cùng một nền tảng đám mây và dùng chung một dịch vụ định danh. Nếu nền tảng hoặc dịch vụ định danh gặp sự cố diện rộng, cả ba dịch vụ có thể ngừng hoạt động. Đây là tập trung gián tiếp qua hạ tầng và phụ thuộc dùng chung.

Rủi ro tập trung cần được nhìn nhận ở cấp dịch vụ, công nghệ, dữ liệu, nhà cung cấp và toàn tổ chức. Việc đánh giá riêng từng nhà cung cấp vẫn cần thiết, nhưng không đủ để hiểu tác động kết hợp khi nhiều dịch vụ cùng phụ thuộc vào một nguồn lực.

## 2. Vì sao rủi ro tập trung quan trọng?

Thuê ngoài giúp tổ chức tiếp cận công nghệ, năng lực và quy mô mà không cần tự xây dựng mọi thành phần. Tuy nhiên, mỗi quan hệ bên ngoài có thể tạo ra phụ thuộc. Khi phụ thuộc tăng mà khả năng thay thế không tăng tương ứng, tổ chức có thể mất quyền chủ động trước sự cố hoặc thay đổi từ nhà cung cấp.

Rủi ro tập trung có thể dẫn đến:

- **Gián đoạn đồng thời:** nhiều hệ thống hoặc quy trình ngừng hoạt động do cùng phụ thuộc một thành phần.
- **Mất khả năng truy cập dữ liệu:** dữ liệu, bản sao lưu hoặc công cụ quản trị cùng nằm trong một miền lỗi.
- **Khó chuyển đổi:** dữ liệu, cấu hình, tích hợp hoặc quy trình gắn chặt với một nền tảng khiến việc chuyển nhà cung cấp mất nhiều thời gian.
- **Suy giảm quyền thương lượng:** tổ chức khó đàm phán giá, điều khoản hoặc mức dịch vụ khi không có lựa chọn thay thế.
- **Lan truyền sự cố:** lỗi, tấn công hoặc sai sót tại một nhà cung cấp ảnh hưởng đến nhiều đơn vị và khách hàng.
- **Tăng tác động từ thay đổi bên ngoài:** sáp nhập, phá sản, thay đổi chiến lược, thay đổi địa điểm hoặc thay đổi điều khoản của nhà cung cấp có thể ảnh hưởng rộng.
- **Rủi ro tuân thủ và quyền riêng tư:** nhiều luồng dữ liệu cùng đi qua một nhà cung cấp hoặc một khu vực xử lý.
- **Khó phục hồi:** nhiều dịch vụ cần cùng một nguồn lực khan hiếm trong thời gian xảy ra sự cố.

Rủi ro tập trung có thể tồn tại ngay cả khi từng nhà cung cấp có đánh giá bảo mật tốt, chứng nhận phù hợp và SLA đáp ứng. Các đánh giá riêng lẻ thường tập trung vào năng lực của từng bên, trong khi câu hỏi về tập trung là tổ chức sẽ chịu ảnh hưởng như thế nào nếu một điểm phụ thuộc chung bị lỗi.

## 3. Phân biệt tập trung nhà cung cấp với các khái niệm liên quan

| Khái niệm | Ý nghĩa | Câu hỏi quản trị |
|---|---|---|
| Vendor risk | Rủi ro phát sinh từ một nhà cung cấp cụ thể | Nhà cung cấp này có thể gây ra vấn đề gì? |
| Vendor concentration risk | Rủi ro do phụ thuộc lớn vào một nhà cung cấp hoặc điểm phụ thuộc chung | Nếu yếu tố tập trung gặp sự cố, bao nhiêu hoạt động bị ảnh hưởng? |
| Single point of failure | Một thành phần mà khi lỗi có thể làm gián đoạn dịch vụ hoặc chuỗi hoạt động mà không có phương án thay thế đủ hiệu quả | Thành phần nào có thể làm dừng dịch vụ? |
| Supply chain risk | Rủi ro phát sinh từ nhà cung cấp, nhà thầu phụ và các tầng trong chuỗi cung ứng | Sự cố ở tầng nào có thể lan đến tổ chức? |
| Geographic concentration | Phụ thuộc vào một khu vực địa lý, vùng hạ tầng hoặc địa điểm vận hành | Một sự kiện tại khu vực có thể ảnh hưởng bao nhiêu dịch vụ? |
| Technology concentration | Phụ thuộc vào cùng nền tảng, công nghệ, giao thức hoặc nhà cung cấp thành phần | Nhiều dịch vụ có cùng miền lỗi kỹ thuật không? |
| Correlated risk | Nhiều rủi ro có khả năng xảy ra cùng lúc hoặc cùng chịu tác động từ một nguyên nhân | Các sự cố có thể đồng thời xảy ra vì điều kiện chung nào? |
| Exit risk | Rủi ro khi chuyển đổi hoặc chấm dứt quan hệ với nhà cung cấp | Tổ chức có thể rời nhà cung cấp trong thời gian và chi phí chấp nhận được không? |

Một tổ chức có thể có rủi ro nhà cung cấp cao nhưng mức tập trung thấp nếu có nhiều lựa chọn thay thế độc lập. Ngược lại, một nhà cung cấp có thể được đánh giá rủi ro riêng lẻ ở mức thấp nhưng vẫn là điểm tập trung quan trọng do nhiều dịch vụ cùng phụ thuộc vào họ.

Single point of failure là một dạng biểu hiện cụ thể của tập trung. Tuy nhiên, rủi ro tập trung còn bao gồm những tình huống không làm ngừng hoàn toàn dịch vụ nhưng khiến nhiều dịch vụ suy giảm đồng thời, chi phí tăng hoặc khả năng chuyển đổi bị hạn chế.

## 4. Các chiều tập trung cần nhận diện

Không nên chỉ đo mức tập trung bằng số lượng hợp đồng hoặc chi phí. Cần xem xét nhiều chiều vì một nhà cung cấp có thể không chiếm tỷ trọng mua sắm lớn nhưng lại kiểm soát một thành phần rất quan trọng.

### 4.1. Tập trung theo nhà cung cấp và tập đoàn

Nhiều hợp đồng có thể được ký với các công ty con hoặc thương hiệu khác nhau thuộc cùng một tập đoàn. Nếu các dịch vụ cùng dựa vào một đơn vị vận hành, trung tâm hỗ trợ, nền tảng hoặc chính sách quản trị chung, mức phụ thuộc có thể cao hơn vẻ ngoài của danh mục.

Khi phân tích cần xác định:

- Pháp nhân ký hợp đồng và công ty mẹ.
- Các công ty liên kết cung cấp dịch vụ hoặc hỗ trợ.
- Hạ tầng và đội vận hành dùng chung.
- Quyền quyết định, khả năng hỗ trợ và khả năng thay thế trong nội bộ tập đoàn.
- Sự kiện có thể ảnh hưởng đồng thời đến nhiều công ty trong cùng nhóm.

### 4.2. Tập trung theo dịch vụ và quy trình

Một nhà cung cấp có thể hỗ trợ nhiều quy trình trọng yếu, chẳng hạn định danh, thanh toán, liên lạc, quản lý đơn hàng hoặc lưu trữ. Tổ chức cần xác định số dịch vụ phụ thuộc, mức độ trọng yếu và khả năng vận hành thay thế khi nhà cung cấp ngừng hoạt động.

Tập trung theo dịch vụ cũng có thể xảy ra khi nhiều nhà cung cấp khác nhau cùng cung cấp một chức năng nhưng tổ chức chỉ có thể vận hành một luồng nghiệp vụ qua một nền tảng duy nhất.

### 4.3. Tập trung theo công nghệ và hạ tầng

Các dịch vụ có tên nhà cung cấp khác nhau vẫn có thể cùng phụ thuộc vào:

- Một nền tảng đám mây hoặc một nhà cung cấp hạ tầng.
- Một dịch vụ định danh, DNS, CDN hoặc mạng truyền dẫn.
- Một cơ sở dữ liệu, hệ điều hành hoặc nền tảng container.
- Một nhà cung cấp chứng thư số, dịch vụ quản lý khóa hoặc hệ thống xác thực.
- Một nền tảng sao lưu hoặc miền quản trị.
- Một bộ thư viện, thành phần phần mềm hoặc dịch vụ cập nhật dùng chung.

Khi đánh giá, cần xem cả lớp công nghệ nền và lớp dịch vụ hiển thị với người dùng. Nhiều dịch vụ độc lập về mặt hợp đồng nhưng có thể không độc lập về kỹ thuật.

### 4.4. Tập trung theo địa lý và miền lỗi

Các hệ thống có thể được đặt ở nhiều trung tâm dữ liệu nhưng vẫn cùng chịu ảnh hưởng bởi một khu vực, nguồn điện, tuyến cáp, vùng thiên tai hoặc miền quản trị. Đặt hai bản sao trong cùng một miền lỗi không tạo ra dự phòng thực sự.

Các câu hỏi cần đặt ra:

- Các vùng dự phòng có độc lập về địa điểm, mạng, điện và vận hành không?
- Có cùng phụ thuộc vào một nhà cung cấp kết nối hoặc dịch vụ định danh không?
- Một sự kiện địa lý có thể ảnh hưởng đến cả môi trường chính và dự phòng không?
- Đội hỗ trợ và năng lực khôi phục có bị tập trung tại một địa điểm không?

### 4.5. Tập trung theo dữ liệu và quyền truy cập

Một nhà cung cấp có thể lưu trữ hoặc xử lý phần lớn dữ liệu nhạy cảm, giữ bản sao lưu, quản lý khóa hoặc có quyền truy cập rộng vào nhiều hệ thống. Ngay cả khi dịch vụ có thể thay thế, việc chuyển dữ liệu và quyền truy cập có thể mất nhiều thời gian.

Phải xác định loại dữ liệu, khối lượng, độ nhạy cảm, vị trí xử lý, quyền quản trị, bản sao lưu và khả năng xuất dữ liệu. Đặc biệt cần xem xét liệu một bên có thể truy cập đồng thời dữ liệu chính, bản sao lưu và nhật ký hay không.

### 4.6. Tập trung theo nhà thầu phụ và chuỗi cung ứng

Một nhà cung cấp trực tiếp có thể thuê các bên khác cung cấp hạ tầng, hỗ trợ, phân tích, bảo trì hoặc xử lý dữ liệu. Nếu nhiều nhà cung cấp trực tiếp cùng sử dụng một subprocessor, rủi ro có thể tập trung ở tầng sâu hơn.

Ví dụ, ba nhà cung cấp SaaS có thể đều sử dụng cùng một nền tảng gửi thông báo. Sự cố tại nền tảng đó có thể ảnh hưởng đồng thời đến giao dịch, cảnh báo an ninh và thông báo khách hàng. Cần nhận diện các bên phụ trọng yếu và các dịch vụ dùng chung có khả năng tạo tác động liên đơn vị.

### 4.7. Tập trung theo nhân lực và năng lực chuyên môn

Một số dịch vụ phụ thuộc vào nhóm chuyên gia nhỏ, nhân sự chủ chốt hoặc đội hỗ trợ ở một địa điểm. Nếu nhiều hệ thống cùng cần nhóm chuyên gia này khi xảy ra sự cố, tổ chức có thể gặp cạnh tranh nguồn lực và chậm phục hồi.

Tập trung nhân lực cũng có thể xuất hiện khi một cá nhân hoặc nhóm nhỏ nắm tri thức vận hành, khóa truy cập hoặc quy trình khôi phục mà không có người thay thế.

## 5. Nguyên nhân hình thành rủi ro tập trung

Rủi ro tập trung thường hình thành qua nhiều quyết định tích lũy, không chỉ do một hợp đồng đơn lẻ.

- **Chuẩn hóa công nghệ:** tổ chức chọn một nền tảng chung để giảm chi phí và đơn giản hóa vận hành.
- **Mua sắm tập trung:** nhiều đơn vị cùng sử dụng một nhà cung cấp do thỏa thuận khung hoặc ưu đãi giá.
- **Tích hợp sâu:** dữ liệu, quy trình và giao diện lập trình phụ thuộc vào dịch vụ cụ thể khiến chuyển đổi khó khăn.
- **Thiếu phương án thay thế:** thị trường có ít nhà cung cấp đáp ứng yêu cầu hoặc tổ chức chưa đánh giá lựa chọn khác.
- **Chi phí chuyển đổi cao:** dữ liệu, cấu hình, kỹ năng và quy trình bị gắn chặt với nền tảng hiện tại.
- **Sáp nhập và hợp nhất:** các hệ thống từng độc lập được chuyển về một nền tảng chung.
- **Thiếu minh bạch chuỗi cung ứng:** tổ chức không biết nhiều nhà cung cấp cùng phụ thuộc một bên thứ tư.
- **Thiếu kế hoạch thoát:** hợp đồng không quy định đầy đủ quyền xuất dữ liệu, hỗ trợ chuyển đổi và thời gian chuyển tiếp.
- **Tối ưu ngắn hạn:** quyết định tập trung được đưa ra để tiết kiệm chi phí mà chưa tính đầy đủ chi phí gián đoạn và phục hồi.

Không phải mọi hình thức tập trung đều xấu. Chuẩn hóa có thể giảm độ phức tạp, tăng khả năng kiểm soát và tạo hiệu quả kinh tế. Vấn đề quản trị là hiểu rõ mức phụ thuộc, hậu quả khi điểm chung thất bại và liệu tổ chức có thể duy trì hoặc chuyển đổi hoạt động trong giới hạn chấp nhận được hay không.

## 6. Quy trình nhận diện mức tập trung

### Bước 1: Xác định phạm vi phân tích

Chọn danh mục nhà cung cấp, dịch vụ, đơn vị, hệ thống hoặc quy trình cần xem xét. Xác định kỳ dữ liệu, loại phụ thuộc và mức chi tiết cần phân tích. Với phạm vi toàn tổ chức, cần bao gồm cả quan hệ do các đơn vị tự đăng ký và dịch vụ dùng chung.

### Bước 2: Chuẩn hóa dữ liệu nhà cung cấp

Đối chiếu mã pháp nhân, tên thương mại, công ty mẹ, công ty con và quan hệ hợp đồng. Tránh xem hai thương hiệu khác nhau là hai nguồn độc lập nếu cùng thuộc một nhóm vận hành hoặc cùng dùng một nền tảng.

### Bước 3: Lập bản đồ dịch vụ và tài sản phụ thuộc

Liên kết mỗi nhà cung cấp với dịch vụ, hệ thống, quy trình, dữ liệu, địa điểm và nhóm người dùng. Xác định dịch vụ nào là trọng yếu và tác động khi ngừng cung cấp.

### Bước 4: Xác định phụ thuộc trực tiếp và gián tiếp

Thu thập thông tin về hạ tầng, nhà thầu phụ, nền tảng dùng chung, dịch vụ xác thực, mạng, lưu trữ, sao lưu và hỗ trợ. Ghi rõ nguồn xác minh và mức độ chắc chắn của từng quan hệ.

### Bước 5: Nhận diện điểm tập trung và miền lỗi

Tìm các thành phần được nhiều dịch vụ sử dụng, các điểm không có phương án thay thế, các quyền quản trị dùng chung và các khu vực có thể chịu sự cố đồng thời. Xác định các đường lan truyền từ một thành phần đến nhiều dịch vụ.

### Bước 6: Đánh giá mức độ ảnh hưởng

Xem xét số lượng dịch vụ, đơn vị, khách hàng, dữ liệu và quy trình có thể bị ảnh hưởng; thời gian gián đoạn; khả năng phục hồi; chi phí; nghĩa vụ pháp lý và tác động uy tín.

### Bước 7: Xem xét khả năng thay thế

Đánh giá thời gian, chi phí, năng lực kỹ thuật, khả năng chuyển dữ liệu, khả năng tương thích và điều kiện hợp đồng. Một nhà cung cấp thay thế trên giấy chưa chắc là lựa chọn khả thi trong thời gian tổ chức cần phục hồi.

### Bước 8: Đánh giá mức tập trung so với khẩu vị

So sánh mức phụ thuộc và tác động tổng hợp với giới hạn đã phê duyệt. Xác định trường hợp cần chuyển cấp, giảm phụ thuộc hoặc bổ sung phương án dự phòng.

### Bước 9: Lập kế hoạch xử lý

Chọn biện pháp phù hợp như đa dạng hóa, dự phòng độc lập, tăng khả năng chuyển đổi, giới hạn phạm vi dữ liệu, bổ sung quyền kiểm toán hoặc cải thiện kế hoạch thoát. Giao chủ sở hữu và thời hạn.

### Bước 10: Theo dõi và cập nhật

Rà soát khi có nhà cung cấp mới, thay đổi dịch vụ, sáp nhập, thay đổi hạ tầng, sự cố, mở rộng dữ liệu hoặc thay đổi chiến lược. Cập nhật bản đồ phụ thuộc và đánh giá lại rủi ro còn lại.

## 7. Bản đồ phụ thuộc và phân tích điểm lỗi đơn

Bản đồ phụ thuộc (dependency map) thể hiện mối liên hệ giữa nhà cung cấp, dịch vụ, công nghệ, dữ liệu và quy trình. Nó giúp nhìn thấy các điểm chung mà danh mục hợp đồng hoặc danh sách nhà cung cấp đơn thuần không thể hiện.

### 7.1. Ví dụ bản đồ phụ thuộc

~~~mermaid
flowchart TD
    A[Nhà cung cấp hạ tầng đám mây] --> B[Nền tảng định danh]
    A --> C[Dịch vụ lưu trữ dữ liệu]
    B --> D[Ứng dụng đơn hàng]
    B --> E[Cổng chăm sóc khách hàng]
    C --> D
    C --> F[Kho dữ liệu phân tích]
    G[Nhà cung cấp SaaS] --> E
    H[Nhà cung cấp thông báo] --> D
    H --> E
    D --> I[Quy trình xử lý đơn hàng]
    E --> J[Quy trình hỗ trợ khách hàng]
    F --> K[Báo cáo vận hành]
~~~

Sơ đồ minh họa cho thấy một nhà cung cấp hạ tầng hỗ trợ nhiều dịch vụ và một nền tảng định danh được nhiều ứng dụng sử dụng. Nếu chỉ xem từng ứng dụng như một dịch vụ độc lập, tổ chức có thể bỏ sót tác động chung.

### 7.2. Câu hỏi phân tích điểm lỗi đơn

- Thành phần nào không có phương án thay thế?
- Nếu thành phần đó ngừng hoạt động, dịch vụ nào bị ảnh hưởng trực tiếp?
- Dịch vụ nào bị ảnh hưởng gián tiếp qua quy trình hoặc dữ liệu?
- Môi trường dự phòng có cùng phụ thuộc vào thành phần đó không?
- Có thể vận hành thủ công trong thời gian gián đoạn không?
- Thời gian khôi phục thực tế đã được kiểm thử chưa?
- Ai có quyền kích hoạt phương án thay thế và có đủ năng lực không?

### 7.3. Độ tin cậy của bản đồ

Bản đồ phụ thuộc cần có chủ sở hữu, ngày cập nhật và nguồn dữ liệu. Thông tin có thể đến từ sơ đồ kiến trúc, hợp đồng, tài liệu nhà cung cấp, danh mục tài sản, phỏng vấn và kết quả kiểm thử. Với các phụ thuộc chưa được xác minh, cần đánh dấu mức độ tin cậy thay vì trình bày như sự thật đã xác nhận.

Không nên chỉ dựa vào sơ đồ do nhà cung cấp cung cấp nếu sơ đồ không phản ánh đúng cấu hình dịch vụ mà tổ chức đang sử dụng. Cần đối chiếu với hợp đồng, cấu hình, luồng dữ liệu và kiến trúc thực tế.

## 8. Đo lường mức độ tập trung

Không có một chỉ số duy nhất phản ánh đầy đủ rủi ro tập trung. Tổ chức nên kết hợp dữ liệu định lượng với đánh giá định tính về tính trọng yếu, khả năng thay thế và phụ thuộc kỹ thuật.

### 8.1. Tỷ trọng chi tiêu

Có thể tính tỷ trọng chi tiêu cho một nhà cung cấp trong tổng chi tiêu thuộc phạm vi:

\[
\text{Tỷ trọng chi tiêu} =
\frac{\text{Chi tiêu cho nhà cung cấp}}{\text{Tổng chi tiêu trong phạm vi}}
\times 100\%
\]

Chỉ số này hữu ích để nhận diện mức phụ thuộc thương mại và sức mạnh thương lượng. Tuy nhiên, nó không phản ánh đầy đủ mức độ trọng yếu. Một dịch vụ giá thấp nhưng không có phương án thay thế vẫn có thể tạo rủi ro tập trung rất cao.

### 8.2. Tỷ trọng dịch vụ hoặc quy trình trọng yếu

Có thể đo số lượng hoặc tỷ lệ dịch vụ trọng yếu phụ thuộc vào một nhà cung cấp, nền tảng hoặc miền lỗi. Khi tính, cần xác định rõ thế nào là dịch vụ trọng yếu và cách xử lý dịch vụ có nhiều thành phần phụ thuộc.

Ví dụ, nếu 6 trong 10 dịch vụ trọng yếu cùng sử dụng một dịch vụ định danh, tỷ lệ phụ thuộc là 60% theo cách đếm dịch vụ. Con số này không thể hiện mức độ ảnh hưởng giống nhau giữa các dịch vụ, vì vậy cần kết hợp trọng số theo mức tác động hoặc thời gian chịu đựng.

### 8.3. Chỉ số tập trung theo phân bổ

Trong phân tích danh mục, có thể sử dụng chỉ số Herfindahl-Hirschman Index (HHI) để mô tả mức độ tập trung theo tỷ trọng:

\[
HHI = \sum_{i=1}^{n} s_i^2
\]

Trong đó \(s_i\) là tỷ trọng của nhà cung cấp \(i\), thường biểu diễn dưới dạng phần thập phân hoặc phần trăm theo một quy ước nhất quán. Nếu dùng tỷ trọng phần trăm, HHI có thang khác so với khi dùng phần thập phân; cần ghi rõ cách tính.

Ví dụ, một danh mục chi tiêu chia đều cho bốn nhà cung cấp có HHI thấp hơn danh mục mà một nhà cung cấp chiếm gần như toàn bộ chi tiêu. HHI có thể hỗ trợ so sánh mức tập trung thương mại, nhưng không tự phản ánh tính độc lập kỹ thuật, chất lượng nhà cung cấp, khả năng thay thế hoặc hậu quả gián đoạn.

### 8.4. Chỉ số phụ thuộc và khả năng thay thế

Các chỉ số bổ sung có thể gồm:

- Số dịch vụ trọng yếu phụ thuộc vào một nhà cung cấp hoặc nền tảng.
- Tỷ lệ dịch vụ có phương án thay thế đã kiểm thử.
- Thời gian chuyển đổi ước tính sang nhà cung cấp khác.
- Tỷ lệ dữ liệu có thể xuất ở định dạng sử dụng được.
- Tỷ lệ thành phần dự phòng độc lập với miền lỗi chính.
- Số subprocessor trọng yếu dùng chung giữa nhiều nhà cung cấp trực tiếp.
- Số quy trình có thể vận hành thủ công khi dịch vụ bên ngoài gián đoạn.
- Tỷ lệ hợp đồng có quyền hỗ trợ chuyển đổi và xóa dữ liệu rõ ràng.

### 8.5. Đánh giá định tính

Đánh giá định tính cần xem xét tính thiết yếu của dịch vụ, mức độ độc lập của phương án dự phòng, độ khó chuyển đổi, khả năng thương lượng và mức độ minh bạch chuỗi cung ứng. Có thể sử dụng thang thấp, trung bình, cao, nhưng cần định nghĩa tiêu chí và ví dụ để các đơn vị áp dụng nhất quán.

### 8.6. Không cộng cơ học các chỉ số

Tỷ trọng chi tiêu, số dịch vụ phụ thuộc, HHI và thời gian chuyển đổi đo những khía cạnh khác nhau. Không nên cộng trực tiếp các con số này thành một điểm tổng nếu chưa có phương pháp, trọng số và cách diễn giải được phê duyệt. Báo cáo nên trình bày từng chiều, nêu giả định và giải thích kết luận quản trị.

## 9. Đánh giá tác động của sự cố tập trung

Để hiểu mức độ rủi ro, cần xây dựng kịch bản thể hiện một điểm phụ thuộc gặp sự cố và tác động lan truyền đến tổ chức.

### 9.1. Các kịch bản thường gặp

- Nhà cung cấp đám mây gặp sự cố vùng hoặc lỗi quản trị diện rộng.
- Nhà cung cấp định danh bị gián đoạn khiến nhiều ứng dụng không thể xác thực.
- Một nhà thầu phụ gặp sự cố bảo mật ảnh hưởng nhiều nhà cung cấp trực tiếp.
- Nhà cung cấp bị tấn công ransomware làm gián đoạn nền tảng và bản sao lưu.
- Nhà cung cấp ngừng hoạt động, phá sản hoặc rút khỏi thị trường.
- Nhà cung cấp thay đổi điều khoản, giá hoặc chính sách khiến dịch vụ không còn khả thi.
- Một chứng thư, khóa hoặc dịch vụ nền hết hạn hoặc bị thu hồi đồng thời trên nhiều hệ thống.
- Sự kiện địa lý ảnh hưởng trung tâm dữ liệu, mạng và đội hỗ trợ cùng khu vực.
- Một lỗi cập nhật phần mềm lan đến nhiều khách hàng và dịch vụ dùng chung.

### 9.2. Phân tích chuỗi tác động

Với mỗi kịch bản, cần mô tả:

1. Sự kiện khởi phát và nguyên nhân có thể.
2. Nhà cung cấp hoặc thành phần bị ảnh hưởng.
3. Dịch vụ, tài sản và dữ liệu phụ thuộc.
4. Hậu quả trực tiếp và gián tiếp.
5. Phạm vi khách hàng, đơn vị và quy trình bị ảnh hưởng.
6. Khả năng phát hiện và thời gian trước khi tác động lan rộng.
7. Phương án duy trì, phục hồi hoặc thay thế.
8. Thời gian, chi phí và nguồn lực cần để khôi phục.
9. Rủi ro còn lại nếu phương án không hoạt động như dự kiến.

### 9.3. Xem xét sự kiện đồng thời

Một số mô hình dự phòng giả định rằng sự cố chính và dự phòng độc lập. Giả định này có thể sai nếu cả hai cùng dùng tài khoản quản trị, mạng, nhà thầu phụ hoặc miền lưu trữ. Khi kiểm tra, cần đưa vào kịch bản nguyên nhân chung (common-cause failure) và xem xét liệu phương án dự phòng có thực sự độc lập hay không.

### 9.4. Đánh giá tác động theo nhiều chiều

| Chiều tác động | Câu hỏi |
|---|---|
| Vận hành | Dịch vụ nào dừng hoặc suy giảm? |
| Tài chính | Mất doanh thu, tăng chi phí hoặc nghĩa vụ bồi thường ở mức nào? |
| Dữ liệu | Dữ liệu có mất, bị lộ, sai lệch hoặc không thể truy cập không? |
| Khách hàng | Bao nhiêu khách hàng bị ảnh hưởng và cam kết nào không được đáp ứng? |
| Pháp lý/tuân thủ | Có nghĩa vụ thông báo, lưu giữ hoặc báo cáo nào được kích hoạt không? |
| Uy tín | Sự cố có ảnh hưởng đến niềm tin hoặc quan hệ đối tác không? |
| Phục hồi | Cần bao lâu, nguồn lực nào và thứ tự khôi phục ra sao? |
| Chiến lược | Tổ chức có bị khóa vào công nghệ hoặc mất khả năng chuyển đổi không? |

## 10. Ví dụ thực tế: nhiều dịch vụ cùng phụ thuộc một nền tảng

Một doanh nghiệp sử dụng bốn dịch vụ: cổng khách hàng, hệ thống quản lý đơn hàng, nền tảng hỗ trợ nhân viên và kho dữ liệu phân tích. Các dịch vụ được mua từ ba nhà cung cấp khác nhau. Khi lập bản đồ phụ thuộc, tổ chức phát hiện cả bốn dịch vụ đều dùng cùng một nền tảng đám mây; ba dịch vụ dùng chung nhà cung cấp định danh; hai dịch vụ lưu bản sao dữ liệu trong cùng miền quản trị.

### 10.1. Rủi ro được nhận diện

Nếu nền tảng đám mây gặp sự cố diện rộng, cổng khách hàng và hệ thống đơn hàng có thể ngừng hoạt động. Nếu dịch vụ định danh bị gián đoạn hoặc tài khoản quản trị chung bị chiếm quyền, nhiều ứng dụng có thể bị ảnh hưởng đồng thời. Nếu miền quản trị bản sao lưu cũng bị xâm phạm, khả năng phục hồi có thể suy giảm.

### 10.2. Đánh giá mức tập trung

Tổ chức không chỉ đếm ba nhà cung cấp trực tiếp. Cần ghi nhận nền tảng đám mây, dịch vụ định danh và miền quản trị bản sao lưu như các điểm phụ thuộc chung. Mức tập trung được xem xét theo số dịch vụ, mức độ trọng yếu, dữ liệu, thời gian chịu đựng và khả năng thay thế.

### 10.3. Biện pháp đề xuất

- Xác định dịch vụ nào cần duy trì khi nền tảng chính không khả dụng.
- Thiết kế phương án định danh dự phòng và kiểm thử quyền truy cập khẩn cấp.
- Lưu bản sao lưu ở miền quản trị và vùng lỗi độc lập phù hợp.
- Xem xét phân tách tài khoản quản trị và thông tin xác thực.
- Xác định khả năng chuyển dịch vụ hoặc dữ liệu sang nền tảng thay thế.
- Thương lượng quyền xuất dữ liệu, hỗ trợ chuyển đổi và thời gian chuyển tiếp.
- Diễn tập kịch bản mất nền tảng và đo thời gian phục hồi thực tế.
- Giao một chủ sở hữu rủi ro tập trung theo dõi các phụ thuộc liên đơn vị.

### 10.4. Kết quả mong muốn

Lãnh đạo hiểu rõ các dịch vụ nào có thể bị ảnh hưởng đồng thời, biết điểm tập trung nào cần ưu tiên xử lý và có bằng chứng về khả năng phục hồi. Nếu tổ chức quyết định tiếp tục sử dụng nền tảng chung vì lợi ích vận hành, quyết định cần đi kèm giới hạn, kiểm soát bù đắp, kế hoạch thoát và cơ chế giám sát.

## 11. Biện pháp xử lý rủi ro tập trung

Không có một giải pháp duy nhất phù hợp với mọi loại tập trung. Tổ chức cần lựa chọn theo mức độ trọng yếu, khả năng thay thế, chi phí, yêu cầu kỹ thuật và khẩu vị rủi ro.

### 11.1. Đa dạng hóa nhà cung cấp

Sử dụng nhiều nhà cung cấp có năng lực độc lập có thể giảm phụ thuộc vào một bên. Tuy nhiên, cần kiểm tra tính độc lập thực sự. Hai nhà cung cấp khác tên nhưng cùng dùng một nền tảng, subprocessor hoặc khu vực có thể không giảm được rủi ro tập trung.

Đa dạng hóa có thể làm tăng chi phí, độ phức tạp tích hợp, yêu cầu kỹ năng và số lượng quan hệ cần giám sát. Chỉ nên áp dụng khi lợi ích giảm rủi ro lớn hơn chi phí và rủi ro vận hành mới.

### 11.2. Dự phòng độc lập

Thiết lập vùng, nền tảng, tuyến mạng, bản sao lưu hoặc cơ chế xác thực dự phòng có miền lỗi độc lập. Cần kiểm thử định kỳ để xác minh dự phòng có thể hoạt động khi thành phần chính gặp sự cố.

Một bản sao chỉ được xem là dự phòng hữu ích khi tổ chức có thể truy cập, khôi phục và vận hành nó trong điều kiện sự cố giả định. Dự phòng không được kiểm thử có thể không hoạt động khi cần.

### 11.3. Tăng khả năng chuyển đổi

Giảm khóa chặt nhà cung cấp (vendor lock-in) bằng cách:

- Duy trì định dạng dữ liệu có thể xuất và tài liệu cấu trúc.
- Sử dụng giao diện và tiêu chuẩn có tính tương thích khi phù hợp.
- Lưu bản sao cấu hình và tài liệu vận hành.
- Xác định cách chuyển danh tính, quyền, nhật ký và khóa.
- Duy trì kỹ năng nội bộ để vận hành hoặc chuyển đổi.
- Kiểm thử chuyển dữ liệu và dịch vụ sang phương án thay thế.

### 11.4. Giảm phạm vi phụ thuộc

Có thể phân tách dữ liệu, dịch vụ hoặc quy trình để một nhà cung cấp không có quyền truy cập hoặc ảnh hưởng quá rộng. Ví dụ, giới hạn tài khoản hỗ trợ, tách miền quản trị, phân vùng mạng và tách bản sao lưu khỏi hệ thống sản xuất.

### 11.5. Tăng kiểm soát hợp đồng và quyền giám sát

Điều khoản hợp đồng có thể yêu cầu:

- Thông báo thay đổi trọng yếu, sự cố và subprocessor.
- Cung cấp báo cáo kiểm soát và bằng chứng theo kỳ.
- Hỗ trợ kiểm toán hoặc đánh giá độc lập.
- Duy trì mức dịch vụ, kế hoạch liên tục và kiểm thử phục hồi.
- Hỗ trợ xuất dữ liệu, chuyển đổi và bàn giao.
- Thông báo sớm khi có nguy cơ ngừng cung cấp hoặc thay đổi chiến lược.

Điều khoản hợp đồng hỗ trợ quản trị nhưng không thay thế phương án kỹ thuật và vận hành. Quyền kiểm toán không giúp khôi phục dịch vụ nếu không có năng lực hoặc phương án thay thế.

### 11.6. Duy trì năng lực nội bộ

Tổ chức có thể duy trì kiến thức, tài liệu, nhân sự và quyền truy cập cần thiết để tiếp quản một phần hoạt động khi nhà cung cấp không thể hỗ trợ. Năng lực nội bộ cần được kiểm thử, không chỉ được ghi trong kế hoạch.

### 11.7. Chấp nhận có điều kiện

Trong một số trường hợp, thị trường chỉ có một nhà cung cấp phù hợp hoặc chi phí đa dạng hóa không tương xứng. Tổ chức có thể chấp nhận rủi ro tập trung trong phạm vi thẩm quyền, nhưng cần nêu rõ lý do, tác động, kiểm soát bù đắp, điều kiện theo dõi, thời hạn rà soát và kế hoạch ứng phó. Chấp nhận rủi ro không làm mất đi sự phụ thuộc thực tế.

## 12. Đánh giá phương án đa nhà cung cấp và multi-cloud

Sử dụng nhiều nhà cung cấp hoặc nhiều nền tảng đám mây có thể giảm một số dạng tập trung, nhưng không tự động bảo đảm khả năng phục hồi.

### 12.1. Lợi ích tiềm năng

- Giảm phụ thuộc vào một nhà cung cấp hoặc một nền tảng.
- Tăng lựa chọn khi thương lượng giá và điều khoản.
- Có thể phân tán miền lỗi địa lý hoặc kỹ thuật.
- Tạo phương án chuyển đổi khi một dịch vụ không còn phù hợp.

### 12.2. Chi phí và rủi ro mới

- Tăng độ phức tạp kiến trúc và tích hợp.
- Cần kỹ năng vận hành nhiều nền tảng.
- Khó đồng nhất danh tính, chính sách và giám sát.
- Tăng số lượng hợp đồng, nhà thầu phụ và nghĩa vụ cần theo dõi.
- Có thể tạo lỗi cấu hình và khoảng trống kiểm soát giữa các nền tảng.
- Chi phí chuyển dữ liệu, lưu trữ và vận hành có thể tăng.

### 12.3. Kiểm tra tính độc lập

Trước khi kết luận đa dạng hóa đã giảm tập trung, cần kiểm tra:

- Hai nhà cung cấp có dùng cùng hạ tầng hoặc subprocessor không?
- Có cùng phụ thuộc vào một dịch vụ định danh, DNS hoặc mạng không?
- Đội vận hành và quyền quản trị có dùng chung không?
- Dữ liệu và bản sao lưu có độc lập về miền quản trị không?
- Có thể chuyển tải thực tế trong thời gian yêu cầu không?
- Có đủ kỹ năng, tài liệu và công cụ để vận hành cả hai nền tảng không?

Mục tiêu là tạo khả năng thay thế thực chất. Số lượng nhà cung cấp tăng nhưng các phụ thuộc chung vẫn còn có thể chỉ làm tăng chi phí quản lý mà không giảm đáng kể rủi ro.

## 13. Kế hoạch thoát và chuyển đổi nhà cung cấp

Kế hoạch thoát (exit plan) mô tả cách tổ chức chấm dứt hoặc chuyển dịch vụ khỏi nhà cung cấp trong điều kiện bình thường hoặc khi có sự cố. Đây là thành phần quan trọng để giảm rủi ro tập trung và vendor lock-in.

### 13.1. Thành phần của kế hoạch thoát

| Thành phần | Nội dung cần xác định |
|---|---|
| Điều kiện kích hoạt | Sự cố kéo dài, vi phạm nghiêm trọng, thay đổi giá, mất năng lực, hết hạn hoặc quyết định chiến lược |
| Phạm vi | Dịch vụ, dữ liệu, hệ thống, người dùng và phụ thuộc cần chuyển |
| Phương án thay thế | Nhà cung cấp mới, năng lực nội bộ hoặc phương án vận hành tạm thời |
| Dữ liệu | Định dạng, phương thức xuất, tính đầy đủ, toàn vẹn và thời hạn |
| Danh tính và quyền | Cấp quyền cho môi trường mới, thu hồi quyền cũ và xử lý tài khoản dịch vụ |
| Tích hợp | API, kết nối, chứng thư, khóa, DNS và luồng dữ liệu |
| Nhân sự và kỹ năng | Nhóm chuyển đổi, chủ sở hữu, chuyên gia và người phê duyệt |
| Thời gian | Mốc chuẩn bị, chuyển đổi, kiểm thử và ngừng dịch vụ cũ |
| Hợp đồng | Thông báo, hỗ trợ chuyển tiếp, phí, quyền dữ liệu và nghĩa vụ sau chấm dứt |
| Kiểm thử | Tiêu chí chấp nhận, kế hoạch quay lui và kết quả diễn tập |
| Xóa dữ liệu | Xác nhận xóa, bản sao lưu và dữ liệu ở subprocessor |
| Rủi ro còn lại | Các phụ thuộc chưa thể loại bỏ và người có thẩm quyền chấp nhận |

### 13.2. Phân biệt exit plan với backup plan

Backup plan thường tập trung vào duy trì hoặc khôi phục dịch vụ sau gián đoạn. Exit plan tập trung vào chuyển đổi hoặc chấm dứt quan hệ với nhà cung cấp. Hai kế hoạch có thể dùng chung một số hoạt động nhưng không giống nhau.

Ví dụ, khôi phục từ bản sao lưu của nhà cung cấp có thể giúp dịch vụ hoạt động trở lại nhưng không giải quyết việc nhà cung cấp mất khả năng cung cấp lâu dài. Kế hoạch thoát cần xem xét chuyển dữ liệu, cấu hình, tích hợp và quy trình sang môi trường khác.

### 13.3. Kiểm thử kế hoạch thoát

Kế hoạch cần được kiểm thử theo mức độ trọng yếu. Có thể thực hiện diễn tập trên tập dữ liệu thử nghiệm, xuất dữ liệu mẫu, khởi chạy dịch vụ thay thế, kiểm tra quyền truy cập hoặc mô phỏng chấm dứt. Ghi lại thời gian, chi phí, lỗi, phụ thuộc và hành động cải thiện.

Một kế hoạch chưa từng thử có thể chứa giả định sai về định dạng dữ liệu, thời gian chuyển đổi, năng lực nhân sự hoặc hỗ trợ của nhà cung cấp. Kết quả kiểm thử cần được dùng để cập nhật kế hoạch và đánh giá lại rủi ro còn lại.

## 14. Theo dõi và cảnh báo rủi ro tập trung

Rủi ro tập trung thay đổi khi tổ chức thêm dịch vụ, hợp nhất hệ thống, thay đổi nhà cung cấp hoặc mở rộng dữ liệu. Cần thiết lập chỉ số và sự kiện kích hoạt để nhận biết xu hướng.

### 14.1. Chỉ số tham khảo

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Tỷ trọng chi tiêu theo nhà cung cấp | Mức phụ thuộc thương mại | Theo dõi xu hướng và khả năng thương lượng |
| HHI danh mục nhà cung cấp | Mức tập trung theo phân bổ đã chọn | So sánh danh mục qua các kỳ với cùng phương pháp |
| Số dịch vụ trọng yếu cùng phụ thuộc một nền tảng | Mức tập trung kỹ thuật | Xác định điểm cần dự phòng hoặc phân tách |
| Tỷ lệ dịch vụ trọng yếu có phương án thay thế đã kiểm thử | Khả năng chuyển đổi thực tế | Đánh giá độ sẵn sàng của kế hoạch thoát |
| Thời gian chuyển đổi ước tính và thực tế | Mức độ khóa chặt và khả năng phục hồi | So sánh với thời gian chịu đựng nghiệp vụ |
| Số subprocessor dùng chung giữa nhiều nhà cung cấp | Mức tập trung gián tiếp | Theo dõi phụ thuộc sâu trong chuỗi cung ứng |
| Tỷ lệ bản sao lưu độc lập miền quản trị | Khả năng phục hồi khi có sự cố chung | Kiểm tra cả khả năng truy cập và khôi phục |
| Số điểm lỗi đơn chưa có biện pháp xử lý | Quy mô phụ thuộc không có dự phòng phù hợp | Chuyển cấp theo mức độ trọng yếu |
| Số dịch vụ bị ảnh hưởng đồng thời trong diễn tập | Tác động lan truyền | Cải thiện thứ tự phục hồi và phương án dự phòng |

### 14.2. Sự kiện kích hoạt đánh giá lại

- Nhà cung cấp sáp nhập, bị mua lại hoặc thay đổi quyền kiểm soát.
- Nhà cung cấp thay đổi hạ tầng, địa điểm hoặc subprocessor.
- Dịch vụ mới được tích hợp vào nền tảng đang có mức tập trung cao.
- Tỷ trọng chi tiêu hoặc số dịch vụ phụ thuộc vượt ngưỡng.
- Nhà cung cấp giảm mức dịch vụ, tăng giá hoặc thông báo rút khỏi thị trường.
- Xảy ra sự cố diện rộng hoặc có dấu hiệu ảnh hưởng chuỗi cung ứng.
- Kế hoạch thoát không đạt kết quả diễn tập.
- Xuất hiện yêu cầu pháp lý, hợp đồng hoặc chiến lược mới.

### 14.3. Ngưỡng và chuyển cấp

Ngưỡng cần được xác định theo khẩu vị và khả năng chịu đựng của tổ chức. Ví dụ, tổ chức có thể yêu cầu mọi dịch vụ trọng yếu phải có phương án thay thế đã kiểm thử; hoặc mọi điểm phụ thuộc chung ảnh hưởng nhiều dịch vụ phải có chủ sở hữu và kế hoạch xử lý. Khi vượt ngưỡng, cần báo cáo đúng cấp có thẩm quyền, nêu rõ phạm vi ảnh hưởng, lựa chọn và thời hạn quyết định.

Không nên đặt ngưỡng chỉ dựa trên tỷ lệ chi tiêu. Một dịch vụ duy nhất có thể tạo rủi ro tập trung cao dù chi phí nhỏ. Cần kết hợp tiêu chí tài chính, kỹ thuật, dữ liệu và khả năng thay thế.

## 15. Quản lý hợp đồng để giảm rủi ro tập trung

Hợp đồng có thể giúp tổ chức giữ khả năng quan sát và chuyển đổi, đặc biệt với dịch vụ trọng yếu. Khi thương lượng hoặc gia hạn, cần xem xét:

- Quyền truy cập dữ liệu và xuất dữ liệu trong định dạng có thể sử dụng.
- Thời hạn và hỗ trợ chuyển đổi khi chấm dứt.
- Thông báo thay đổi trọng yếu về hạ tầng, địa điểm và subprocessor.
- Quyền kiểm toán hoặc nhận báo cáo assurance phù hợp.
- Nghĩa vụ duy trì kế hoạch liên tục và kiểm thử phục hồi.
- Thời gian thông báo khi dịch vụ suy giảm hoặc có nguy cơ ngừng cung cấp.
- Quyền truy cập nhật ký và bằng chứng cần thiết khi điều tra.
- Nghĩa vụ xóa dữ liệu và xác nhận sau chấm dứt.
- Hỗ trợ trong giai đoạn chuyển tiếp và giới hạn phí chuyển đổi.
- Điều kiện xử lý khi nhà cung cấp mất khả năng thanh toán hoặc rút dịch vụ.

Điều khoản cần phù hợp với dịch vụ và pháp luật áp dụng. Một quyền xuất dữ liệu trên hợp đồng không đủ nếu định dạng không đầy đủ, thời gian xuất quá dài hoặc dữ liệu phụ thuộc vào dịch vụ độc quyền không thể chuyển đổi.

## 16. Vai trò và trách nhiệm

Quản lý rủi ro tập trung cần sự phối hợp giữa chủ sở hữu dịch vụ, mua sắm, CNTT, an toàn thông tin, quản lý rủi ro và lãnh đạo.

| Vai trò | Trách nhiệm |
|---|---|
| Ban lãnh đạo/ủy ban rủi ro | Xem xét mức tập trung toàn tổ chức, khẩu vị, quyết định đầu tư và chấp nhận rủi ro theo thẩm quyền |
| Chủ sở hữu dịch vụ | Xác định mức độ trọng yếu, phụ thuộc, tác động và phương án duy trì dịch vụ |
| Chủ sở hữu quan hệ nhà cung cấp | Duy trì thông tin, theo dõi thay đổi, hợp đồng và hiệu suất |
| Mua sắm | Theo dõi chi tiêu, danh mục, lựa chọn và chiến lược đa dạng hóa |
| CNTT/kiến trúc | Lập bản đồ hạ tầng, tích hợp, miền lỗi và khả năng chuyển đổi |
| An toàn thông tin | Đánh giá quyền truy cập, dữ liệu, kiểm soát kỹ thuật và rủi ro chuỗi cung ứng |
| Quản lý liên tục kinh doanh | Xác định thời gian chịu đựng, RTO/RPO và phương án duy trì |
| Pháp chế/quản lý hợp đồng | Đánh giá quyền dữ liệu, hỗ trợ chuyển đổi, thông báo và điều khoản chấm dứt |
| Quản lý rủi ro | Chuẩn hóa phương pháp, tổng hợp, theo dõi ngưỡng và báo cáo rủi ro còn lại |
| Kiểm toán nội bộ | Đánh giá độc lập tính đầy đủ của bản đồ phụ thuộc, kiểm soát và bằng chứng |

Một nhà cung cấp có thể ảnh hưởng nhiều đơn vị. Vì vậy, cần có chủ sở hữu rủi ro tổng thể hoặc đầu mối điều phối khi mức tập trung vượt phạm vi một đơn vị. Chủ sở hữu từng dịch vụ vẫn chịu trách nhiệm về dữ liệu và phụ thuộc trong phạm vi mình quản lý.

## 17. Bằng chứng cần lưu

Để chứng minh rủi ro tập trung được nhận diện và quản lý, tổ chức nên lưu:

- Danh mục nhà cung cấp và dịch vụ có định danh ổn định.
- Bản đồ quan hệ pháp nhân, tập đoàn và subprocessor.
- Sơ đồ kiến trúc, luồng dữ liệu và bản đồ phụ thuộc.
- Danh sách dịch vụ trọng yếu và phân tích tác động nghiệp vụ.
- Dữ liệu chi tiêu, tỷ trọng và phương pháp tính chỉ số tập trung.
- Kịch bản sự cố chung và kết quả phân tích tác động.
- Đánh giá khả năng thay thế, thời gian và chi phí chuyển đổi.
- Hợp đồng, SLA, DPA, điều khoản xuất dữ liệu và chấm dứt.
- Kế hoạch liên tục, kế hoạch thoát và kết quả diễn tập.
- Quyết định chấp nhận rủi ro, điều kiện, thời hạn và người phê duyệt.
- Kế hoạch hành động, chủ sở hữu, tiến độ và bằng chứng hoàn tất.
- Lịch sử thay đổi, sự cố và kết quả rà soát định kỳ.

Hồ sơ cần ghi nguồn, ngày cập nhật, người xác nhận và giới hạn thông tin. Với phụ thuộc do nhà cung cấp công bố nhưng chưa được kiểm chứng độc lập, cần đánh dấu rõ mức độ tin cậy.

## 18. Những sai lầm thường gặp

- **Chỉ đo theo chi tiêu:** bỏ qua dịch vụ giá thấp nhưng không có phương án thay thế.
- **Đếm số nhà cung cấp trực tiếp:** không nhận diện nền tảng và subprocessor dùng chung.
- **Coi nhiều thương hiệu là nhiều nguồn độc lập:** không xem xét công ty mẹ và hạ tầng chung.
- **Giả định dự phòng độc lập:** cả môi trường chính và dự phòng cùng miền lỗi hoặc miền quản trị.
- **Đánh giá từng nhà cung cấp riêng lẻ:** không phân tích tác động đồng thời lên nhiều dịch vụ.
- **Nhầm đa dạng hóa với khả năng phục hồi:** có nhiều hợp đồng nhưng chưa thể chuyển dịch vụ trong thời gian cần thiết.
- **Bỏ qua dữ liệu và quyền truy cập:** không xem xét nơi lưu dữ liệu, bản sao lưu và quyền quản trị.
- **Không kiểm thử kế hoạch thoát:** dựa trên cam kết hoặc tài liệu mà chưa chứng minh khả năng chuyển đổi.
- **Tối ưu chi phí ngắn hạn:** tập trung dịch vụ để giảm giá nhưng không tính chi phí gián đoạn và khóa chặt.
- **Không có chủ sở hữu liên đơn vị:** nhiều đơn vị cùng phụ thuộc nhưng không ai quản lý rủi ro tổng thể.
- **Dùng một điểm tổng thiếu căn cứ:** cộng các chỉ số khác đơn vị thành con số khó diễn giải.
- **Không cập nhật sau thay đổi:** bỏ qua việc nhà cung cấp đổi hạ tầng, subprocessor hoặc chiến lược.
- **Chấp nhận rủi ro không thời hạn:** phụ thuộc tập trung tồn tại mà không có điều kiện, ngưỡng hoặc ngày rà soát.

## 19. Bài tập tự kiểm tra

**Tình huống:** Một tổ chức tài chính sử dụng bốn nhà cung cấp trực tiếp cho dịch vụ ngân hàng số, quản lý quan hệ khách hàng, gửi thông báo và phân tích dữ liệu. Khi rà soát kiến trúc, nhóm CNTT phát hiện ba dịch vụ cùng sử dụng một nhà cung cấp đám mây; cả bốn dịch vụ đều dùng chung một dịch vụ định danh; hai nhà cung cấp trực tiếp sử dụng cùng một subprocessor để lưu trữ nhật ký. Tổ chức có bản sao lưu nhưng chưa kiểm thử việc khôi phục khi dịch vụ định danh không khả dụng. Hợp đồng với các nhà cung cấp chưa quy định thống nhất thời gian hỗ trợ chuyển đổi.

Hãy thực hiện các yêu cầu sau:

1. Xác định các chiều tập trung trong tình huống và phân biệt phụ thuộc trực tiếp với gián tiếp.
2. Vẽ hoặc mô tả bản đồ phụ thuộc và xác định các điểm lỗi đơn.
3. Xây dựng ít nhất hai kịch bản sự cố chung và phân tích dịch vụ, dữ liệu, quy trình bị ảnh hưởng.
4. Đề xuất các chỉ số để theo dõi mức tập trung và khả năng thay thế.
5. Đề xuất biện pháp ngắn hạn và dài hạn, bao gồm kiểm soát truy cập, dự phòng và đa dạng hóa.
6. Nêu những điều khoản cần bổ sung khi gia hạn hợp đồng.
7. Xác định bằng chứng cần thu thập để chứng minh phương án dự phòng và kế hoạch thoát có hiệu lực.

Một phương án phù hợp cần nhận diện tập trung hạ tầng, định danh và subprocessor; không kết luận rằng bốn nhà cung cấp trực tiếp đồng nghĩa có bốn miền lỗi độc lập. Kịch bản nên bao gồm gián đoạn dịch vụ định danh và sự cố tại nền tảng đám mây. Biện pháp cần kiểm thử truy cập khẩn cấp, xác minh miền quản trị bản sao lưu, đánh giá phương án định danh thay thế và xây dựng kế hoạch chuyển đổi có thời gian, người chịu trách nhiệm. Hợp đồng cần làm rõ hỗ trợ chuyển đổi, xuất dữ liệu, thông báo thay đổi và quyền nhận bằng chứng. Kết quả diễn tập cần được lưu để đánh giá khả năng phục hồi thực tế.

## Kết luận

Vendor concentration là rủi ro phát sinh khi tổ chức phụ thuộc đáng kể vào một nhà cung cấp hoặc một điểm phụ thuộc chung trong chuỗi cung ứng. Rủi ro có thể tập trung theo pháp nhân, dịch vụ, công nghệ, địa lý, dữ liệu, nhân lực hoặc subprocessor và có thể làm nhiều hoạt động bị ảnh hưởng đồng thời. Quản lý hiệu quả cần lập bản đồ phụ thuộc, đánh giá tác động kết hợp, đo lường nhiều chiều, so sánh với khẩu vị và khả năng chịu đựng, đồng thời thiết kế phương án thay thế và kế hoạch thoát có thể kiểm thử. Việc đa dạng hóa chỉ có giá trị khi các lựa chọn thực sự độc lập và tổ chức có thể chuyển đổi trong thời gian cần thiết.
