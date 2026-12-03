# Phân tích dependency

Trong quản trị rủi ro an toàn thông tin, một tài sản hoặc dịch vụ hiếm khi hoạt động độc lập. Ứng dụng có thể phụ thuộc vào cơ sở dữ liệu, dịch vụ định danh, mạng, nền tảng đám mây, nhân sự vận hành và nhà cung cấp bên ngoài. Một thay đổi hoặc sự cố ở một thành phần có thể ảnh hưởng đến nhiều thành phần khác, kể cả những hệ thống không nằm trực tiếp trong phạm vi ban đầu.

**Phân tích dependency (phân tích sự phụ thuộc)** là hoạt động nhận diện, mô tả và đánh giá các mối quan hệ mà trong đó một tài sản, quy trình hoặc dịch vụ cần một thành phần khác để vận hành, xử lý dữ liệu, duy trì kiểm soát hoặc phục hồi. Hoạt động này giúp tổ chức hiểu rủi ro có thể lan truyền qua những đường nào, thành phần nào có vai trò trọng yếu, nơi nào tập trung nhiều phụ thuộc và cần ưu tiên bảo vệ hoặc dự phòng ở đâu.

Bài học trình bày cách lập bản đồ phụ thuộc, đánh giá mức độ quan trọng, tìm điểm lỗi đơn và rủi ro dây chuyền, xác minh bằng chứng, rồi chuyển kết quả thành kịch bản rủi ro có thể quản trị. Nội dung đặt trong phạm vi quản trị rủi ro an toàn thông tin: từ nhận diện tài sản và nguồn rủi ro đến đánh giá tác động, lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại.

## 1. Dependency là gì?

**Dependency (sự phụ thuộc)** là mối quan hệ trong đó một thành phần cần một thành phần khác để thực hiện chức năng, cung cấp dịch vụ, xử lý hoặc bảo vệ thông tin, đáp ứng nghĩa vụ hay khôi phục hoạt động. Thành phần được hỗ trợ thường được gọi là *dependent* (bên phụ thuộc); thành phần cung cấp năng lực hoặc đầu vào được gọi là *dependency* (thành phần phụ thuộc được sử dụng).

Ví dụ, cổng dịch vụ khách hàng phụ thuộc vào:

- Dịch vụ định danh để xác thực người dùng và nhân viên hỗ trợ.
- Cơ sở dữ liệu để lưu hồ sơ và trạng thái yêu cầu.
- Dịch vụ DNS, mạng và cân bằng tải để người dùng truy cập.
- Nền tảng đám mây để chạy ứng dụng và lưu trữ dữ liệu.
- Nhà cung cấp gửi email hoặc tin nhắn để thông báo cho khách hàng.
- Nhân sự vận hành để theo dõi, xử lý sự cố và khôi phục dịch vụ.
- Hệ thống sao lưu và khóa mã hóa để khôi phục dữ liệu an toàn.

Nếu dịch vụ định danh ngừng hoạt động, người dùng có thể không đăng nhập được dù ứng dụng và cơ sở dữ liệu vẫn chạy. Nếu dịch vụ gửi email bị gián đoạn, cổng có thể vẫn tiếp nhận yêu cầu nhưng khách hàng không nhận được thông báo. Hai tình huống đều liên quan đến phụ thuộc, nhưng ảnh hưởng đến chức năng và mục tiêu khác nhau.

Phân tích phụ thuộc không chỉ hỏi “hệ thống này kết nối với hệ thống nào?”. Cần xác định thành phần nào cung cấp chức năng gì, cho ai, trong điều kiện nào, với mức độ cần thiết ra sao và có phương án thay thế hay không.

## 2. Phân biệt dependency với kết nối, tài sản và rủi ro

Một kết nối kỹ thuật có thể là bằng chứng của phụ thuộc, nhưng không phải mọi kết nối đều tạo ra sự phụ thuộc trọng yếu. Hai hệ thống có thể trao đổi dữ liệu không thường xuyên mà không ảnh hưởng đến hoạt động chính khi kết nối bị mất. Ngược lại, một dịch vụ không có kết nối mạng trực tiếp vẫn có thể là phụ thuộc quan trọng, chẳng hạn người nắm giữ khóa giải mã, quy trình phê duyệt thủ công hoặc nhà cung cấp duy trì giấy phép phần mềm.

| Khái niệm | Nội dung | Ví dụ |
|---|---|---|
| Tài sản | Thứ có giá trị đối với tổ chức và cần được bảo vệ hoặc quản lý | Dữ liệu khách hàng, ứng dụng, máy chủ, thương hiệu |
| Kết nối | Đường trao đổi tín hiệu, dữ liệu hoặc quyền truy cập giữa các thành phần | API từ cổng dịch vụ đến hệ thống thanh toán |
| Dependency | Quan hệ cần thiết để một thành phần thực hiện chức năng hoặc đáp ứng mục tiêu | Cổng dịch vụ cần hệ thống định danh để xác thực |
| Risk source | Yếu tố hoặc tổ hợp yếu tố có khả năng làm phát sinh rủi ro | Nhà cung cấp định danh; lỗi cấu hình; thiếu nhân sự dự phòng |
| Risk event | Sự kiện có thể xảy ra và gây ra hậu quả | Dịch vụ định danh ngừng hoạt động khiến khách hàng không đăng nhập được |
| Consequence/impact | Kết quả và ảnh hưởng đến mục tiêu | Gián đoạn giao dịch, vi phạm SLA, mất doanh thu hoặc niềm tin |

Dependency là quan hệ trong mô hình hoạt động. Bản thân quan hệ đó chưa nhất thiết là một rủi ro. Rủi ro hình thành khi có điều kiện bất lợi tác động đến thành phần phụ thuộc, làm suy giảm chức năng hoặc kiểm soát và gây hậu quả đối với mục tiêu. Vì vậy, hồ sơ rủi ro cần ghi rõ cả quan hệ phụ thuộc và kịch bản sự kiện có thể phát sinh.

## 3. Các loại phụ thuộc cần nhận diện

Một hệ thống thường có nhiều loại phụ thuộc cùng lúc. Phân loại giúp nhóm phân tích không bỏ sót những yếu tố khó nhìn thấy trên sơ đồ kiến trúc kỹ thuật.

| Loại phụ thuộc | Nội dung | Ví dụ |
|---|---|---|
| Ứng dụng và dịch vụ | Thành phần phần mềm cần dịch vụ khác để cung cấp chức năng | Ứng dụng gọi API định danh, thanh toán hoặc gửi thông báo |
| Hạ tầng và nền tảng | Hoạt động cần điện, mạng, DNS, lưu trữ, máy chủ, ảo hóa hoặc nền tảng đám mây | Cụm ứng dụng cần vùng mạng và dịch vụ lưu trữ dùng chung |
| Dữ liệu | Xử lý cần dữ liệu nguồn, dữ liệu tham chiếu, đồng bộ hoặc bản ghi chính xác | Hệ thống tính phí cần bảng giá và hồ sơ khách hàng cập nhật |
| Danh tính và quyền truy cập | Hoạt động cần tài khoản, xác thực, cấp quyền hoặc quản lý đặc quyền | Quản trị viên cần hệ thống IAM và kho bí mật để đăng nhập |
| Mật mã và khóa | Bảo vệ hoặc sử dụng dữ liệu cần khóa, chứng thư, HSM hoặc dịch vụ quản lý khóa | Ứng dụng cần khóa KMS để giải mã dữ liệu đã mã hóa |
| Con người và kỹ năng | Quy trình cần cá nhân, nhóm chuyên môn hoặc quyền phê duyệt | Chỉ một nhóm nhỏ có thể khôi phục cơ sở dữ liệu |
| Quy trình và kiểm soát | Hoạt động cần bước phê duyệt, kiểm tra, đối soát hoặc bàn giao | Triển khai thay đổi cần phê duyệt và xác minh độc lập |
| Nhà cung cấp và bên thứ ba | Dịch vụ cần hàng hóa, dịch vụ, hỗ trợ hoặc cam kết từ tổ chức ngoài | Nhà cung cấp SOC, trung tâm dữ liệu, đường truyền hoặc SaaS |
| Địa điểm và môi trường vật lý | Hoạt động cần địa điểm, nguồn điện, làm mát, kiểm soát ra vào hoặc vận chuyển | Phòng máy cần hệ thống làm mát và nguồn điện dự phòng |
| Pháp lý và hợp đồng | Hoạt động cần quyền sử dụng, giấy phép, chấp thuận hoặc đáp ứng điều kiện hợp đồng | Dịch vụ cần giấy phép phần mềm và quyền xử lý dữ liệu |
| Phục hồi và ứng phó | Khả năng khôi phục cần bản sao lưu, tài liệu, nhân lực, khóa và môi trường dự phòng | Khôi phục hệ thống cần bản sao lưu cùng khóa mã hóa và tài khoản khẩn cấp |

Các loại này không loại trừ lẫn nhau. Một dịch vụ đám mây có thể đồng thời là phụ thuộc hạ tầng, nhà cung cấp, dữ liệu, danh tính và phục hồi. Khi lập bản đồ, nên ghi theo chức năng mà thành phần cung cấp thay vì cố ép mỗi thành phần vào một nhãn duy nhất.

## 4. Chiều và mức độ của phụ thuộc

### 4.1. Phụ thuộc đầu vào và phụ thuộc đầu ra

Phụ thuộc đầu vào (*upstream dependency*) là thành phần cung cấp điều kiện hoặc đầu vào cho hệ thống đang xét. Phụ thuộc đầu ra (*downstream dependency*) là hệ thống, quy trình hoặc bên nhận cần đầu ra từ thành phần đang xét.

Ví dụ trong chuỗi xử lý đơn hàng:

```text
Nhà cung cấp định danh ──┐
                         ↓
                  Cổng đặt hàng
                         ↓
                   Dịch vụ đơn hàng
                    ↙          ↘
          Kho hàng              Thanh toán
             ↓                     ↓
       Dịch vụ giao hàng      Đối soát kế toán
```

Nếu dịch vụ đơn hàng không hoạt động, các hệ thống downstream có thể thiếu dữ liệu để tiếp tục. Nếu dịch vụ định danh upstream gặp sự cố, người dùng có thể không khởi tạo được đơn hàng. Nhìn cả hai chiều giúp đánh giá tác động lan truyền và xác định nơi cần thông báo khi có thay đổi hoặc sự cố.

### 4.2. Phụ thuộc trực tiếp và gián tiếp

Phụ thuộc trực tiếp là quan hệ giữa hai thành phần có tương tác hoặc cung cấp đầu vào trực tiếp cho nhau. Phụ thuộc gián tiếp xuất hiện qua một hoặc nhiều thành phần trung gian.

Ví dụ, ứng dụng nghiệp vụ gọi trực tiếp dịch vụ định danh. Hệ thống báo cáo có thể phụ thuộc gián tiếp vào dịch vụ định danh thông qua kho dữ liệu và nền tảng phân tích. Khi một thành phần dùng chung nằm ở đầu chuỗi, tác động có thể lan đến nhiều hệ thống dù chúng không gọi thành phần đó trực tiếp.

### 4.3. Phụ thuộc bắt buộc, có thể thay thế và có điều kiện

- **Bắt buộc:** nếu thành phần không sẵn sàng, chức năng liên quan không thể tiếp tục hoặc không thể đáp ứng yêu cầu tối thiểu.
- **Có thể thay thế:** có thành phần khác cung cấp chức năng tương đương, nhưng cần kiểm tra thời gian chuyển đổi, năng lực và điều kiện hợp đồng.
- **Có điều kiện:** chỉ cần thành phần trong một thời điểm, loại giao dịch hoặc tình huống cụ thể, ví dụ dịch vụ ký số chỉ cần khi phê duyệt hợp đồng.
- **Có thể suy giảm:** hệ thống vẫn hoạt động khi phụ thuộc lỗi nhưng mất một phần chức năng, hiệu năng hoặc mức bảo đảm.

Không nên đánh giá một phụ thuộc là “có thể thay thế” chỉ vì trên thị trường có nhà cung cấp khác. Cần xác minh khả năng chuyển dữ liệu, tương thích, quyền sử dụng, thời gian triển khai, năng lực nhà cung cấp thay thế, yêu cầu pháp lý và kết quả kiểm thử chuyển đổi.

### 4.4. Phụ thuộc một chiều và phụ thuộc vòng

Trong một số kiến trúc, hai thành phần có thể chờ lẫn nhau hoặc cùng phụ thuộc vào một dịch vụ thứ ba. Quan hệ vòng có thể làm phức tạp trình tự khởi động, xử lý sự cố và phục hồi. Ví dụ, hệ thống giám sát cần dịch vụ định danh để đăng nhập, trong khi nhóm vận hành lại cần hệ thống giám sát để phát hiện sự cố định danh. Nếu không có tài khoản khẩn cấp và kênh giám sát độc lập, tổ chức có thể mất khả năng quan sát chính thành phần mình cần khôi phục.

## 5. Vì sao phân tích dependency quan trọng với nhận diện rủi ro?

Phân tích phụ thuộc mở rộng phạm vi nhận diện từ tài sản đơn lẻ sang chuỗi cung cấp dịch vụ. Một ứng dụng có thể được bảo vệ tốt nhưng vẫn chịu rủi ro lớn do phụ thuộc vào nhà cung cấp, dữ liệu, nhân sự hoặc hạ tầng không được quản lý tương xứng.

Phân tích này giúp:

1. **Phát hiện tài sản và bên liên quan bị bỏ sót.** Hệ thống trọng yếu có thể cần dịch vụ dùng chung, tài khoản dịch vụ, chứng thư, khóa, hợp đồng và nhân sự hỗ trợ.
2. **Hiểu tác động dây chuyền.** Một lỗi ở thành phần trung tâm có thể ảnh hưởng nhiều quy trình và dịch vụ downstream.
3. **Nhận diện điểm lỗi đơn.** Một thành phần không có phương án thay thế có thể làm dừng toàn bộ chức năng quan trọng.
4. **Phát hiện rủi ro tập trung.** Nhiều dịch vụ có thể phụ thuộc cùng nhà cung cấp, vùng địa lý, nền tảng hoặc đội ngũ.
5. **Đánh giá đúng mức độ trọng yếu.** Một thành phần kỹ thuật nhỏ có thể rất quan trọng nếu nhiều dịch vụ không thể hoạt động khi thiếu nó.
6. **Thiết kế biện pháp ứng phó phù hợp.** Kết quả giúp xác định nơi cần dự phòng, phân tách, giám sát, hợp đồng SLA hoặc phương án thoát nhà cung cấp.
7. **Cải thiện ứng phó và phục hồi.** Đội ứng phó biết thứ tự khôi phục, đầu mối liên hệ và các điều kiện cần thiết để khởi động lại dịch vụ.

Ví dụ, máy chủ báo cáo có thể không được xếp loại trọng yếu nếu chỉ xét người dùng trực tiếp. Nhưng nếu báo cáo đó là nguồn duy nhất cung cấp dữ liệu cho cơ quan quản lý đúng hạn, phụ thuộc dữ liệu và nghĩa vụ tuân thủ có thể làm mức độ quan trọng cao hơn đánh giá ban đầu.

## 6. Cách thực hiện phân tích dependency

Phân tích nên bắt đầu từ một dịch vụ, quy trình hoặc tài sản có phạm vi xác định. Sau đó lần theo các đầu vào, đầu ra và năng lực hỗ trợ cho đến khi tìm được các phụ thuộc có ý nghĩa đối với mục tiêu. Không cần vẽ mọi kết nối kỹ thuật; cần tập trung vào quan hệ có thể làm thay đổi rủi ro, khả năng hoạt động hoặc phục hồi.

### Bước 1: Chọn phạm vi và mục tiêu

Xác định dịch vụ, quy trình, sản phẩm, dữ liệu hoặc hệ thống cần phân tích. Nêu mục tiêu cần duy trì, người dùng, thời gian hoạt động, nghĩa vụ và mức độ ảnh hưởng nếu chức năng bị suy giảm.

Ví dụ, phạm vi “cổng dịch vụ khách hàng” cần làm rõ có bao gồm xác thực, tiếp nhận yêu cầu, tra cứu hồ sơ, gửi thông báo, lưu trữ và hỗ trợ vận hành hay không. Nếu phạm vi quá rộng, bản đồ khó kiểm soát; nếu quá hẹp, các phụ thuộc quan trọng có thể nằm ngoài ranh giới.

### Bước 2: Xác định chức năng và luồng công việc

Mô tả các chức năng chính và luồng xử lý từ đầu đến cuối. Xác định đầu vào, đầu ra, điểm kiểm soát, người thực hiện và thời điểm cần chức năng. Có thể dùng sơ đồ quy trình, sơ đồ kiến trúc, luồng dữ liệu, danh mục tài sản và hồ sơ BIA làm đầu vào.

### Bước 3: Lần theo phụ thuộc kỹ thuật và phi kỹ thuật

Với từng chức năng, hỏi:

- Thành phần nào cung cấp dữ liệu, dịch vụ hoặc quyền truy cập?
- Hệ thống cần hạ tầng, mạng, DNS, điện, lưu trữ hoặc nền tảng nào?
- Có nhà cung cấp, bên xử lý dữ liệu, đơn vị hỗ trợ hoặc giấy phép nào liên quan?
- Ai có kỹ năng hoặc quyền đặc biệt để vận hành, thay đổi và khôi phục?
- Quy trình phê duyệt, đối soát, bàn giao hoặc kiểm soát nào phải hoàn tất?
- Khi phục hồi, cần khóa, chứng thư, tài khoản khẩn cấp, bản sao lưu hoặc tài liệu nào?

Lần theo cả phụ thuộc trực tiếp và gián tiếp. Với thành phần dùng chung, ghi nhận tất cả dịch vụ phụ thuộc có liên quan để thấy phạm vi ảnh hưởng.

### Bước 4: Ghi quan hệ vào bản đồ phụ thuộc

Mỗi quan hệ nên có thành phần cung cấp, thành phần nhận, chức năng được cung cấp, chiều phụ thuộc, loại phụ thuộc, chủ sở hữu và nguồn bằng chứng. Ghi thêm mức độ bắt buộc, thời gian có thể gián đoạn, khả năng thay thế và cách phát hiện khi thành phần lỗi.

### Bước 5: Đánh giá mức độ quan trọng

Xem xét tác động nếu phụ thuộc mất, suy giảm, bị xâm phạm hoặc cung cấp dữ liệu sai. Đánh giá theo các chiều bảo mật, toàn vẹn, sẵn sàng, quyền riêng tư, tuân thủ, tài chính, an toàn con người và uy tín nếu phù hợp. Cần phân biệt tác động ngắn hạn với tác động kéo dài, và tác động trực tiếp với tác động lan truyền.

### Bước 6: Tìm điểm yếu trong cấu trúc phụ thuộc

Kiểm tra điểm lỗi đơn, thiếu dự phòng, phụ thuộc tập trung, vùng lỗi chung, quyền truy cập quá rộng, kênh quản trị dùng chung, thiếu khả năng giám sát, thiếu phương án thay thế và phụ thuộc vào cá nhân duy nhất. Xem xét liệu các thành phần dự phòng có thực sự độc lập hay cùng dùng điện, mạng, tài khoản, vùng đám mây hoặc nhà cung cấp.

### Bước 7: Xây dựng kịch bản rủi ro

Kết nối nguồn rủi ro, thành phần phụ thuộc, sự kiện, hậu quả và mục tiêu bị ảnh hưởng. Mô tả điều kiện khiến tác động lan truyền. Một kịch bản tốt chỉ rõ hệ thống hoặc quy trình nào bị ảnh hưởng, chức năng nào suy giảm và khoảng thời gian hoặc điều kiện nào làm hậu quả trở nên đáng kể.

### Bước 8: Xác minh với chủ sở hữu và bằng chứng

Đối chiếu bản đồ với nhóm kỹ thuật, chủ sở hữu quy trình, chủ sở hữu dữ liệu, quản lý nhà cung cấp và nhân sự vận hành. Xác minh bằng cấu hình, nhật ký, hợp đồng, sơ đồ, kết quả kiểm thử và quan sát thực tế. Ghi rõ thông tin nào đã xác minh, thông tin nào là giả định và ai cần xác nhận.

### Bước 9: Ưu tiên và cập nhật hồ sơ

Xếp thứ tự xử lý theo mức độ trọng yếu, phạm vi lan truyền, thời gian thay thế, khả năng phục hồi, mức độ tập trung và rủi ro còn lại. Cập nhật bản đồ tài sản/phụ thuộc, Risk Register, kế hoạch xử lý, hồ sơ nhà cung cấp và tài liệu ứng phó theo quy trình của tổ chức.

## 7. Bản đồ dependency và thông tin cần ghi nhận

Bản đồ phụ thuộc có thể thể hiện bằng bảng, sơ đồ luồng hoặc đồ thị. Với hệ thống nhỏ, bảng quan hệ có thể đủ. Với hệ thống lớn, sơ đồ nhiều lớp hoặc đồ thị có hướng giúp nhìn thấy thành phần dùng chung và đường lan truyền.

Một bản ghi quan hệ nên có các trường sau:

| Trường | Mô tả |
|---|---|
| Dependent | Thành phần hoặc dịch vụ đang cần hỗ trợ |
| Dependency | Thành phần cung cấp năng lực hoặc đầu vào |
| Chức năng phụ thuộc | Dữ liệu, xác thực, tính toán, lưu trữ, thông báo, vận hành hoặc phục hồi |
| Chiều và cấp độ | Upstream/downstream; trực tiếp/gián tiếp |
| Mức cần thiết | Bắt buộc, có điều kiện, có thể suy giảm hoặc có thể thay thế |
| Thời gian gián đoạn chấp nhận được | Khoảng thời gian thành phần có thể không sẵn sàng trước khi mục tiêu bị ảnh hưởng đáng kể |
| Mức độ quan trọng | Ảnh hưởng đến dịch vụ, dữ liệu, nghĩa vụ và khả năng phục hồi |
| Chủ sở hữu/đầu mối | Người hoặc đơn vị chịu trách nhiệm và liên hệ khi có sự cố |
| Phương án thay thế | Dự phòng, thủ công, nhà cung cấp khác hoặc quy trình thay thế |
| Bằng chứng và ngày xác minh | Sơ đồ, cấu hình, hợp đồng, kiểm thử, nhật ký và thời điểm kiểm tra |

Ví dụ bảng quan hệ:

| Thành phần phụ thuộc | Thành phần được phụ thuộc | Chức năng | Đặc điểm | Vấn đề cần kiểm tra |
|---|---|---|---|---|
| Cổng khách hàng | Dịch vụ định danh | Xác thực người dùng | Bắt buộc khi đăng nhập | Có tài khoản khẩn cấp và phương án khi IdP lỗi không? |
| Cổng khách hàng | Cơ sở dữ liệu hồ sơ | Đọc/ghi hồ sơ | Bắt buộc | Có bản sao, kiểm thử khôi phục và phân tách quyền không? |
| Dịch vụ đơn hàng | Dịch vụ thanh toán | Thu tiền và nhận trạng thái | Bắt buộc cho giao dịch trực tuyến | Có cơ chế đối soát khi timeout hoặc kết quả không rõ không? |
| Hệ thống giám sát | Nền tảng log | Thu thập sự kiện | Quan trọng cho phát hiện | Log có bị mất khi nền tảng dùng chung gặp sự cố không? |
| Quy trình khôi phục | Kho khóa mã hóa | Giải mã bản sao lưu | Bắt buộc khi khôi phục dữ liệu mã hóa | Có người và quyền truy cập dự phòng an toàn không? |

Sơ đồ nên có chú giải và ngày cập nhật. Mỗi mũi tên cần thể hiện hướng cung cấp dịch vụ hoặc dữ liệu. Nếu sơ đồ chỉ có các đường nối mà không mô tả chức năng và chiều phụ thuộc, người xem khó suy ra tác động khi một thành phần bị lỗi.

## 8. Đánh giá điểm lỗi đơn, phụ thuộc tập trung và tác động dây chuyền

### 8.1. Điểm lỗi đơn (single point of failure)

Điểm lỗi đơn là thành phần hoặc điều kiện mà khi mất khả năng hoạt động có thể làm gián đoạn một chức năng quan trọng do không có phương án thay thế đủ hiệu quả. Nó có thể là máy chủ, vùng mạng, nhà cung cấp, tài khoản quản trị, khóa mã hóa, người có chuyên môn hoặc một bước phê duyệt duy nhất.

Không phải mọi thành phần đơn lẻ đều là điểm lỗi đơn. Cần kiểm tra tác động của việc mất thành phần, thời gian có thể chịu gián đoạn, phương án dự phòng và khả năng chuyển đổi đã được kiểm thử. Một máy chủ đơn có thể không phải điểm lỗi đơn nếu dịch vụ được thiết kế để tự động chuyển sang cụm dự phòng độc lập; ngược lại, hai máy chủ dự phòng vẫn có thể cùng thất bại nếu dùng chung nguồn điện hoặc vùng lỗi.

### 8.2. Phụ thuộc tập trung (concentration dependency)

Phụ thuộc tập trung xuất hiện khi nhiều dịch vụ, quy trình hoặc đơn vị cùng dựa vào một thành phần, nhà cung cấp, địa điểm, công nghệ hoặc nhóm nhân sự. Thành phần đó trở thành điểm có khả năng tạo tác động diện rộng.

Ví dụ, nhiều ứng dụng cùng dùng một nền tảng định danh. Việc nền tảng đó gặp sự cố có thể làm người dùng không truy cập được hàng loạt dịch vụ. Dùng một nhà cung cấp duy nhất có thể giảm chi phí và độ phức tạp, nhưng cũng làm tăng mức tập trung. Tổ chức cần đánh giá mức độ chấp nhận, khả năng thay thế và kế hoạch liên tục kinh doanh.

### 8.3. Tác động dây chuyền và nguyên nhân chung

Tác động dây chuyền (*cascading impact*) xảy ra khi sự cố ở một thành phần truyền qua quan hệ phụ thuộc và làm suy giảm các thành phần khác. Nguyên nhân chung (*common cause*) là một điều kiện có thể ảnh hưởng đồng thời đến nhiều thành phần tưởng như độc lập, ví dụ mất điện diện rộng, lỗi cấu hình lan truyền, chứng thư gốc hết hạn, tài khoản quản trị dùng chung bị xâm phạm hoặc sự cố tại cùng một nhà cung cấp.

Để nhận diện, hãy hỏi:

- Nếu thành phần này mất hoàn toàn, những dịch vụ nào dừng hoặc suy giảm?
- Nếu thành phần chỉ trả dữ liệu sai hoặc chậm, hệ thống nhận có thể phát hiện và xử lý không?
- Các phương án dự phòng có độc lập về địa điểm, mạng, danh tính, điện, dữ liệu và nhà cung cấp không?
- Một lỗi cấu hình hoặc cập nhật có thể lan sang bao nhiêu môi trường?
- Có thể cô lập thành phần lỗi mà vẫn duy trì chức năng quan trọng không?
- Thứ tự khởi động và phục hồi có phụ thuộc vòng hoặc phụ thuộc chưa được ghi nhận không?

### 8.4. Ví dụ về tác động lan truyền

Giả sử một tổ chức sử dụng cùng dịch vụ định danh cho cổng khách hàng, hệ thống hỗ trợ, bảng điều khiển vận hành và nền tảng quản trị đám mây. Một thay đổi cấu hình tại dịch vụ định danh làm lỗi xác thực. Người dùng không đăng nhập được; nhân viên hỗ trợ không truy cập được công cụ xử lý; đội vận hành gặp khó khăn khi đăng nhập bảng điều khiển; quá trình khôi phục cũng chậm do tài khoản quản trị khẩn cấp chưa được kiểm thử.

Sự cố ban đầu chỉ xảy ra ở một dịch vụ nhưng ảnh hưởng lan rộng do nhiều chức năng dùng chung phụ thuộc vào nó. Phân tích cần ghi nhận các dịch vụ bị ảnh hưởng, mức độ phụ thuộc, đường quản trị thay thế, phương án liên lạc ngoài băng và thứ tự phục hồi. Bằng chứng có thể gồm sơ đồ tích hợp, cấu hình IdP, nhật ký đăng nhập, kết quả diễn tập và danh sách tài khoản khẩn cấp.

## 9. Liên hệ dependency với BIA, kiến trúc và quản lý nhà cung cấp

Phân tích phụ thuộc bổ trợ cho các hoạt động quản trị khác. Kết quả cần được đối chiếu để tránh tạo ra nhiều danh sách rời rạc hoặc các kết luận mâu thuẫn.

| Hoạt động | Mối liên hệ với phân tích dependency | Cách sử dụng kết quả |
|---|---|---|
| Business Impact Analysis (BIA) | Xác định tài nguyên và dịch vụ cần thiết để duy trì hoặc khôi phục quy trình | Đưa phụ thuộc vào phân tích tác động, RTO/RPO và thứ tự phục hồi |
| Quản lý tài sản | Xác định thành phần, chủ sở hữu, phân loại và vòng đời | Bổ sung quan hệ phụ thuộc vào hồ sơ tài sản và mức độ trọng yếu |
| Kiến trúc hệ thống | Mô tả thành phần, giao diện, luồng dữ liệu và vùng lỗi | Phát hiện kết nối dùng chung, phụ thuộc vòng và điểm lỗi đơn |
| Quản lý nhà cung cấp | Đánh giá dịch vụ bên ngoài và phụ thuộc chuỗi cung ứng | Xác định dịch vụ trọng yếu, nhà cung cấp phụ, quyền kiểm toán và kế hoạch thoát |
| Business Continuity/Disaster Recovery | Xác định điều kiện cần để duy trì và khôi phục hoạt động | Thiết kế kịch bản diễn tập, thứ tự khôi phục và phương án thay thế |
| Quản lý thay đổi | Đánh giá ảnh hưởng khi thêm, bỏ hoặc thay đổi thành phần | Cập nhật bản đồ phụ thuộc và đánh giá rủi ro trước khi triển khai |
| Quản lý sự cố | Tìm phạm vi ảnh hưởng và thành phần liên quan | Khoanh vùng, thông báo đúng đầu mối và tránh tái diễn |

BIA thường tập trung vào tác động của gián đoạn đối với quy trình và thời gian khôi phục. Phân tích dependency bổ sung câu trả lời về thành phần nào cần thiết để quy trình hoạt động và quan hệ nào có thể làm quá trình phục hồi thất bại. Hai hoạt động cần trao đổi dữ liệu: kết quả BIA giúp xác định phụ thuộc quan trọng; bản đồ phụ thuộc giúp BIA không bỏ sót thành phần hỗ trợ.

Với nhà cung cấp, cần lần theo chuỗi phụ thuộc khi có thể. Một nhà cung cấp SaaS có thể sử dụng hạ tầng, dịch vụ định danh hoặc trung tâm dữ liệu của nhà cung cấp khác. Tổ chức không phải lúc nào cũng có quyền truy cập đầy đủ thông tin của các tầng sâu, nhưng cần yêu cầu mức minh bạch phù hợp với tính trọng yếu, xem xét báo cáo bảo đảm, điều khoản thông báo sự cố, quyền kiểm toán và kế hoạch liên tục của nhà cung cấp.

## 10. Ví dụ thực hành: phân tích dependency cho hệ thống xử lý thanh toán

Một doanh nghiệp vận hành hệ thống thanh toán trực tuyến. Khách hàng khởi tạo giao dịch trên ứng dụng; hệ thống xác thực người dùng, kiểm tra đơn hàng, gửi yêu cầu đến cổng thanh toán bên ngoài, cập nhật trạng thái vào cơ sở dữ liệu và gửi thông báo.

### 10.1. Xác định chuỗi phụ thuộc

| Chức năng | Phụ thuộc | Điều gì có thể xảy ra khi phụ thuộc lỗi? |
|---|---|---|
| Đăng nhập | Dịch vụ định danh, DNS, mạng | Khách hàng không thể bắt đầu giao dịch |
| Kiểm tra đơn hàng | Cơ sở dữ liệu đơn hàng, dịch vụ giá | Giao dịch bị từ chối hoặc dùng dữ liệu cũ |
| Xử lý thanh toán | Cổng thanh toán, kết nối mạng, chứng thư | Giao dịch timeout hoặc không nhận được trạng thái |
| Cập nhật trạng thái | Cơ sở dữ liệu, hàng đợi thông điệp | Trạng thái đơn hàng không đồng nhất với trạng thái thanh toán |
| Thông báo | Dịch vụ email/SMS | Khách hàng không nhận được xác nhận |
| Đối soát | Báo cáo từ cổng thanh toán, hệ thống kế toán | Khó xác định giao dịch thành công hay thất bại |
| Phục hồi | Bản sao lưu, khóa mã hóa, tài khoản quản trị | Khôi phục chậm hoặc dữ liệu không thể sử dụng |

### 10.2. Nhận diện kịch bản rủi ro

Một kịch bản đáng chú ý xuất hiện khi kết nối đến cổng thanh toán bị gián đoạn sau khi nhà cung cấp đã xử lý giao dịch nhưng trước khi hệ thống nội bộ nhận được phản hồi. Nếu ứng dụng tự động gửi lại yêu cầu mà không có cơ chế idempotency hoặc đối soát, khách hàng có thể bị ghi nhận giao dịch trùng hoặc trạng thái đơn hàng không chính xác.

Kịch bản có thể được ghi như sau:

> Do kết nối đến nhà cung cấp thanh toán bị gián đoạn và cơ chế xử lý giao dịch không đối chiếu được trạng thái cuối, yêu cầu thanh toán có thể được gửi lại hoặc trạng thái đơn hàng không được cập nhật chính xác. Điều này có thể dẫn đến ghi nhận trùng, tranh chấp với khách hàng, sai lệch kế toán và phát sinh chi phí xử lý.

Nguồn rủi ro gồm sự cố mạng, lỗi dịch vụ nhà cung cấp và thiết kế xử lý timeout chưa đầy đủ. Phụ thuộc quan trọng là cổng thanh toán và luồng phản hồi trạng thái. Sự kiện là giao dịch không được xác nhận hoặc bị xử lý lặp; hậu quả là sai lệch tài chính và ảnh hưởng trải nghiệm khách hàng.

### 10.3. Đề xuất kiểm soát và bằng chứng

Tổ chức có thể yêu cầu mã giao dịch duy nhất, cơ chế idempotency, hàng đợi xử lý có kiểm soát, truy vấn trạng thái trước khi gửi lại, quy trình đối soát cuối ngày và cảnh báo giao dịch ở trạng thái không xác định quá thời hạn. Cần kiểm thử tình huống mất kết nối tại các thời điểm khác nhau, ghi nhận nhật ký đầu gửi và phản hồi, xác minh quyền truy cập và lưu bằng chứng đối soát.

Với phụ thuộc nhà cung cấp, cần làm rõ SLA, kênh hỗ trợ sự cố, cơ chế thông báo, khả năng truy vấn giao dịch, thời gian khôi phục và trách nhiệm xử lý tranh chấp. Nếu nhà cung cấp không cung cấp đủ khả năng hỗ trợ, tổ chức phải đánh giá lại mức phụ thuộc và xem xét phương án thay thế hoặc kiểm soát bù trừ.

## 11. Đưa kết quả vào hồ sơ rủi ro và kế hoạch xử lý

Phân tích dependency nên tạo ra đầu ra có thể sử dụng trong quản trị. Tùy phạm vi, đầu ra có thể gồm bản đồ quan hệ, danh sách phụ thuộc trọng yếu, danh sách điểm lỗi đơn, hồ sơ nhà cung cấp, kịch bản rủi ro, yêu cầu kiểm soát và kế hoạch cải thiện.

Một bản ghi rủi ro liên quan đến phụ thuộc có thể gồm:

| Trường | Ví dụ nội dung |
|---|---|
| Mục tiêu/dịch vụ | Duy trì cổng dịch vụ khách hàng |
| Thành phần phụ thuộc | Dịch vụ định danh tập trung |
| Quan hệ phụ thuộc | Cổng khách hàng và công cụ hỗ trợ đều cần IdP để xác thực |
| Nguồn rủi ro | Lỗi cấu hình, sự cố nhà cung cấp, tài khoản quản trị bị xâm phạm |
| Sự kiện | Dịch vụ định danh không sẵn sàng hoặc từ chối xác thực hợp lệ |
| Hậu quả | Khách hàng không đăng nhập được; nhân viên khó hỗ trợ; thời gian phục hồi tăng |
| Phạm vi lan truyền | Cổng khách hàng, hệ thống hỗ trợ và bảng điều khiển vận hành |
| Kiểm soát hiện có | Giám sát, cấu hình dự phòng, tài khoản khẩn cấp, quy trình thông báo |
| Khoảng trống | Tài khoản khẩn cấp chưa diễn tập; dự phòng cùng phụ thuộc một vùng mạng |
| Hành động | Kiểm thử phương án độc lập, bổ sung giám sát và quy trình chuyển đổi |
| Chủ sở hữu/bằng chứng | Chủ sở hữu dịch vụ; sơ đồ kiến trúc, nhật ký, kết quả diễn tập |

Khi đề xuất hành động, cần gắn với đường phụ thuộc đã xác định. Ví dụ, nếu rủi ro đến từ việc nhiều hệ thống dùng chung một nhà cung cấp, biện pháp có thể là dự phòng độc lập, giảm tập trung, cải thiện hợp đồng hoặc tăng khả năng chuyển đổi. Nếu rủi ro đến từ một cá nhân nắm giữ kiến thức khôi phục duy nhất, cần tài liệu hóa, đào tạo chéo và kiểm thử bàn giao.

Không phải lúc nào cũng cần loại bỏ phụ thuộc. Dùng dịch vụ dùng chung hoặc nhà cung cấp chuyên môn có thể giúp tăng hiệu quả và chất lượng kiểm soát. Quyết định phù hợp phụ thuộc vào mức độ trọng yếu, khả năng thay thế, điều kiện hợp đồng, chi phí và rủi ro còn lại. Mục tiêu là hiểu và quản lý phụ thuộc theo mức độ quan trọng.

## 12. Duy trì và cập nhật bản đồ phụ thuộc

Bản đồ phụ thuộc nhanh chóng lỗi thời nếu không gắn với quản lý thay đổi và vòng đời tài sản. Một quan hệ có thể thay đổi khi ứng dụng chuyển môi trường, nhà cung cấp đổi hạ tầng, dữ liệu chuyển vùng, API mới được triển khai, nhân sự thay đổi hoặc phương án phục hồi được cập nhật.

Nên cập nhật khi:

- Tạo mới, nâng cấp, thay thế hoặc ngừng một hệ thống/dịch vụ.
- Thêm API, luồng dữ liệu, tài khoản dịch vụ hoặc kết nối từ đối tác.
- Thay đổi nhà cung cấp, vùng triển khai, kiến trúc mạng hoặc nền tảng lưu trữ.
- Thay đổi quy trình nghiệp vụ, mục tiêu khôi phục hoặc phân loại dữ liệu.
- Xảy ra sự cố, near miss, kiểm thử phục hồi thất bại hoặc phát hiện điểm lỗi đơn.
- Thay đổi nhân sự chủ chốt, quyền quản trị hoặc nhà cung cấp hỗ trợ.

Chủ sở hữu dịch vụ nên xác nhận các phụ thuộc trọng yếu theo chu kỳ phù hợp. Bộ phận kiến trúc hoặc vận hành có thể quản lý bản đồ kỹ thuật; bộ phận quản trị rủi ro tổng hợp quan hệ có ý nghĩa đối với mục tiêu và hồ sơ rủi ro. Với phụ thuộc bên ngoài, chủ sở hữu nhà cung cấp cần xác minh thông tin qua hợp đồng, báo cáo bảo đảm, trao đổi định kỳ và thông báo thay đổi.

Chất lượng bản đồ có thể theo dõi bằng các chỉ số như tỷ lệ dịch vụ trọng yếu đã có bản đồ được xác nhận, tỷ lệ phụ thuộc trọng yếu có chủ sở hữu, số điểm lỗi đơn chưa có kế hoạch, số nhà cung cấp trọng yếu chưa có phương án thoát và tỷ lệ thay đổi hệ thống đã cập nhật quan hệ phụ thuộc. Chỉ số cần có định nghĩa và phạm vi rõ để so sánh qua thời gian.

## 13. Những sai lầm thường gặp

- **Chỉ lập sơ đồ kết nối kỹ thuật:** Sơ đồ có thể bỏ sót con người, quy trình, hợp đồng, giấy phép, khóa mã hóa và phụ thuộc phục hồi. Hãy xem cả kỹ thuật lẫn vận hành.
- **Chỉ xem phụ thuộc trực tiếp:** Thành phần dùng chung có thể nằm cách vài tầng và vẫn tạo tác động lan truyền. Cần lần theo đến các phụ thuộc gián tiếp quan trọng.
- **Nhầm dự phòng với độc lập:** Hai máy chủ hoặc hai đường truyền có thể cùng dùng một nguồn điện, tài khoản, vùng địa lý hoặc nhà cung cấp. Phải kiểm tra vùng lỗi chung.
- **Đánh giá thấp nhà cung cấp phụ:** Dịch vụ thuê ngoài có thể phụ thuộc vào hạ tầng hoặc dịch vụ khác. Yêu cầu mức minh bạch phù hợp với tính trọng yếu.
- **Không xác định chức năng được cung cấp:** Chỉ ghi “ứng dụng A phụ thuộc ứng dụng B” không cho biết mất chức năng nào và ảnh hưởng ra sao.
- **Bỏ qua dữ liệu sai hoặc chậm:** Phụ thuộc không chỉ là khả năng sẵn sàng. Dữ liệu không chính xác, không toàn vẹn hoặc đến muộn cũng có thể gây rủi ro.
- **Không kiểm thử phương án thay thế:** Một nhà cung cấp khác hoặc quy trình thủ công trên giấy chưa chứng minh rằng chuyển đổi có thể thực hiện trong thời gian yêu cầu.
- **Bản đồ không có chủ sở hữu và ngày xác minh:** Không ai chịu trách nhiệm cập nhật thì sơ đồ nhanh chóng mất giá trị.
- **Chỉ ưu tiên theo quy mô thiết bị:** Một thành phần nhỏ nhưng là mắt xích bắt buộc có thể quan trọng hơn một hệ thống lớn có thể thay thế dễ dàng.
- **Không liên kết kết quả với Risk Register:** Nếu phát hiện điểm lỗi đơn nhưng không tạo hành động, chủ sở hữu và thời hạn, phân tích khó tạo ra cải thiện thực tế.

## 14. Bài tập tự kiểm tra

Một bệnh viện sử dụng hệ thống hồ sơ bệnh án điện tử. Hệ thống chạy trên nền tảng đám mây, xác thực qua một dịch vụ định danh tập trung, lấy kết quả xét nghiệm từ hệ thống phòng xét nghiệm và lưu bản sao lưu đã mã hóa. Chỉ hai nhân viên có quyền truy cập kho khóa khôi phục. Dịch vụ định danh và hệ thống giám sát đều do cùng một nhà cung cấp vận hành.

Hãy thực hiện phân tích dependency cho tình huống trên:

1. Liệt kê ít nhất năm phụ thuộc thuộc các loại khác nhau.
2. Xác định phụ thuộc upstream, downstream, trực tiếp và gián tiếp.
3. Chỉ ra điểm lỗi đơn hoặc phụ thuộc tập trung có thể tồn tại.
4. Mô tả một kịch bản tác động dây chuyền và các mục tiêu bị ảnh hưởng.
5. Nêu bằng chứng cần thu thập để xác minh và ba hành động giảm rủi ro ưu tiên.

**Gợi ý trả lời:**

- Các phụ thuộc gồm nền tảng đám mây, dịch vụ định danh, hệ thống phòng xét nghiệm, kho khóa mã hóa, nhân sự có quyền khôi phục, dịch vụ giám sát và mạng kết nối.
- Dịch vụ định danh là upstream trực tiếp của hệ thống hồ sơ khi hệ thống gọi nó để xác thực. Hệ thống hồ sơ là downstream của dịch vụ định danh. Khả năng khôi phục dữ liệu phụ thuộc gián tiếp vào bản sao lưu, kho khóa, quyền truy cập và nhân sự có kỹ năng.
- Hai nhân viên nắm quyền truy cập kho khóa có thể tạo điểm lỗi đơn về nhân sự. Dịch vụ định danh và giám sát cùng một nhà cung cấp tạo phụ thuộc tập trung. Cần xác minh hai dịch vụ có dùng chung hạ tầng hoặc vùng lỗi hay không.
- Nếu nhà cung cấp gặp sự cố, nhân viên có thể không đăng nhập được hồ sơ bệnh án và công cụ giám sát; việc phát hiện, điều phối và khôi phục bị chậm. Nếu kho khóa không thể truy cập, bản sao lưu mã hóa có thể không khôi phục được. Mục tiêu bị ảnh hưởng gồm tính sẵn sàng, tính toàn vẹn và khả năng bảo vệ thông tin bệnh nhân.
- Bằng chứng gồm sơ đồ kiến trúc, hợp đồng và SLA, danh sách quyền, nhật ký xác thực, cấu hình vùng dự phòng, hồ sơ sao lưu, danh sách người giữ khóa và kết quả diễn tập khôi phục. Hành động ưu tiên có thể gồm đào tạo thêm người đủ thẩm quyền, kiểm thử quyền khẩn cấp và đánh giá phương án dự phòng độc lập cho dịch vụ định danh/giám sát.

Không nên kết luận rằng nhà cung cấp chắc chắn là điểm lỗi đơn chỉ từ việc hai dịch vụ cùng do một bên vận hành. Cần xác minh kiến trúc, vùng lỗi, cam kết dịch vụ và khả năng chuyển đổi. Tương tự, có hai người giữ khóa chưa bảo đảm khả năng phục hồi nếu cả hai không thể tiếp cận hoặc quy trình phê duyệt không hoạt động trong tình huống khẩn cấp.

## 15. Kết nối phân tích dependency với chu trình quản trị rủi ro

Phân tích dependency cung cấp ngữ cảnh để nhận diện nguồn rủi ro, mô tả sự kiện và xác định phạm vi hậu quả. Kết quả được dùng để đánh giá khả năng xảy ra và tác động, so sánh với khẩu vị rủi ro, lựa chọn biện pháp xử lý, xác định chủ sở hữu và theo dõi rủi ro còn lại.

```text
Chọn dịch vụ, quy trình hoặc tài sản
                ↓
       Lập bản đồ phụ thuộc
                ↓
Đánh giá mức quan trọng và khả năng thay thế
                ↓
Tìm điểm lỗi đơn, tập trung và nguyên nhân chung
                ↓
      Xây dựng kịch bản rủi ro
                ↓
Đánh giá → Xử lý → Theo dõi rủi ro còn lại
                ↓
     Cập nhật khi có thay đổi
```

Một bản đồ phụ thuộc hữu ích phải giúp người quản trị trả lời được: dịch vụ cần những gì để hoạt động; thành phần nào có thể làm gián đoạn nhiều mục tiêu; tổ chức có thể thay thế hoặc khôi phục trong bao lâu; ai chịu trách nhiệm; và bằng chứng nào chứng minh phương án dự phòng có hiệu lực. Khi trả lời được những câu hỏi đó, tổ chức có cơ sở ưu tiên nguồn lực và quản lý rủi ro an toàn thông tin xuyên suốt các quan hệ phụ thuộc.
