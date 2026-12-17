# Hiển thị màn hình gọi số với thông tin nhận diện phù hợp quyền riêng tư

> **Trọng tâm bài học:** Trong mô hình học tập này, màn hình và loa công cộng chỉ công bố mã gọi tạm thời, điểm đến trung tính và lời hướng dẫn ngắn. **Nguyên tắc cốt lõi:** Việc xác minh người bệnh được thực hiện riêng tại điểm phục vụ, bởi người có quyền. Mã gọi số không phải bằng chứng danh tính hoặc quyền nhận dịch vụ, kết quả, thuốc hay tiền hoàn.

## Mục tiêu học tập

- Phân biệt ít nhất sáu đối tượng: hồ sơ người bệnh, lịch hẹn, lượt khám, phiếu hàng đợi, chỉ định dịch vụ và kết quả.
- Lập ma trận thông tin cho ba bề mặt: bảng công cộng, bàn nhân viên và kênh cá nhân đã xác thực.
- Viết quy tắc cấp, gọi lại, chuyển điểm và thu hồi mã gọi mà không biến mã đó thành định danh người bệnh.
- Mô tả cách hỗ trợ người khó nghe, khó nhìn hoặc không dùng điện thoại mà không công bố thêm thông tin nhận diện.
- Đưa ra kết quả kỳ vọng khi lịch hẹn trùng, hồ sơ trùng, dịch vụ đã thu tiền bị hủy hoặc kết quả có phiên bản điều chỉnh.

## 1. Bài toán nghiệp vụ và giới hạn

Màn hình ở khu vực chờ giúp người bệnh biết **đến lượt nào, cần đến đâu và cần làm gì tiếp theo**. Màn hình đó có thể được nhìn thấy bởi người đi cùng, khách thăm, nhân viên không tham gia phục vụ và người quay phim tại sảnh. Loa gọi số còn truyền thông tin ra ngoài vùng nhìn của màn hình. Vì vậy, thiết kế đúng không chỉ là che vài ký tự trong họ tên, mà là quyết định thông tin nào thực sự cần được đưa ra từng kênh.

Bài học thuộc nghiệp vụ vận hành cơ sở y tế: từ đặt lịch, tiếp nhận và quản lý lượt khám đến điều phối dịch vụ, trả kết quả, cấp phát thuốc, viện phí và đối chiếu bảo hiểm. Nội dung chỉ phân tích quyền hiển thị và điều phối hàng đợi. Không hướng dẫn chẩn đoán, điều trị, xác định mức độ ưu tiên lâm sàng hoặc thiết lập một màn hình thật.

Toàn bộ cơ sở, mã hồ sơ, mã lịch hẹn, mã lượt khám, mã gọi và số tiền dưới đây là **dữ liệu giả lập**. Các thời hạn hiển thị là giả định thiết kế để kiểm thử, không phải thời hạn pháp luật hay quy định áp dụng cho mọi cơ sở.

## 2. Nhận diện để điều phối khác với xác minh danh tính

### 2.1. Những đối tượng không được đánh đồng

| Đối tượng | Ví dụ giả lập | Vai trò trong nghiệp vụ | Có được đưa lên bảng công cộng theo bài này? |
|---|---|---|---|
| Hồ sơ người bệnh | `NB-G001` | Gắn thông tin hành chính và liên kết dữ liệu của một người theo quy tắc cơ sở | Không |
| Lịch hẹn | `LH-G021` | Ghi một lần đặt trước nguồn lực, thời gian, địa điểm | Không |
| Lượt khám/lượt phục vụ | `LK-G031` | Ghi nhận lần tương tác thực tế, có thể liên quan lịch hẹn hoặc tiếp nhận trực tiếp | Không |
| Phiếu hàng đợi | `HD-G041` | Ghi vị trí, trạng thái điều phối của một công việc tại một điểm phục vụ | Không đưa khóa nội bộ |
| Mã gọi tạm thời | `Q7M2` | Giúp người giữ phiếu biết khi nào cần đến điểm phục vụ | Có, trong thời gian và khu vực được phép |
| Chỉ định dịch vụ | `CD-G051` | Ghi yêu cầu dịch vụ và trạng thái xử lý riêng của dịch vụ | Không |
| Kết quả | `KQ-G061`, phiên bản 1 và 2 | Ghi thông tin kết quả, trạng thái phát hành và quan hệ phiên bản | Không |
| Giao dịch viện phí | `PT-G071`, `HT-G072` | Theo dõi thu tiền, hoàn tiền, nghĩa vụ từng bên và đối chiếu | Không |

Một lịch hẹn không tự chứng minh người bệnh đã đến. Một lượt khám có thể phát sinh nhiều công việc chờ ở những điểm khác nhau. Một phiếu hàng đợi chuyển trạng thái không đồng nghĩa chỉ định đã thực hiện, kết quả đã phát hành hoặc viện phí đã được thanh toán. Tài liệu [HL7 FHIR R4 về quản trị hành chính](https://hl7.org/fhir/R4/administration-module.html) tách Patient, Appointment và Encounter thành các khái niệm riêng; bảng trên vận dụng sự phân biệt đó vào mô hình hàng đợi giả lập, không khẳng định mã gọi là một tài nguyên FHIR chuẩn.

### 2.2. Mã gọi là bí danh có phạm vi, không phải dữ liệu vô danh

Trong bài này, từ *token hàng đợi* chỉ **mã gọi tạm thời**. Nó không phải token đăng nhập, không phải mật khẩu và không cấp quyền truy cập dữ liệu.

Mã `Q7M2` cần đủ dễ đọc để nhận ra trên phiếu và trên bảng. Tuy nhiên, người khác có thể nhìn người cầm phiếu đứng dậy khi mã đó được gọi, rồi liên hệ mã với một cá nhân. Khu vực chờ hoặc điểm đến cũng có thể gợi ý loại dịch vụ. Bởi vậy:

- Không gọi dữ liệu đã thay họ tên bằng mã là “vô danh hoàn toàn”.
- Không cho phép nhập mã công cộng để xem hồ sơ, kết quả hay công nợ.
- Không dùng mã gọi làm điều kiện duy nhất để nhận kết quả, nhận thuốc hoặc hoàn tiền.
- Không suy ra mã từ mã hồ sơ, số giấy tờ, số thẻ bảo hiểm, số điện thoại, ngày sinh hoặc một phần của chúng.
- Không dùng mã có tiền tố mang nghĩa bệnh, loại xét nghiệm, quyền lợi bảo hiểm hay lý do ưu tiên.
- Không cố định một mã cho cùng người qua nhiều ngày đến khám.

Ngay cả họ tên viết tắt cộng năm sinh cũng có thể nhận diện một người trong nhóm chờ nhỏ. Đây không phải lựa chọn mặc định của bài. Nếu thực tế cần phương án khác, BA phải lập yêu cầu thay đổi, mục đích, rủi ro và người có thẩm quyền phê duyệt; nhân viên tại quầy không tự thêm tên lên bảng để giải quyết nhầm số.

### 2.3. Điểm đến cũng là một trường cần đánh giá

`Điểm 04` là nhãn điều hướng trung tính của ví dụ. Trái lại, một nhãn điểm đến chứa tên một dịch vụ nhạy cảm có thể làm lộ thông tin dù không có họ tên. BA cần đánh giá cả:

1. Nội dung dòng gọi số.
2. Tên màn hình, tiêu đề khu vực và biển hướng dẫn xung quanh.
3. Phạm vi loa, hướng màn hình và nơi khách có thể đứng nhìn.
4. Khả năng liên hệ mã giữa bảng tại các khu vực khác nhau.

Dùng nhãn trung tính phải đi kèm chỉ dẫn đường đi dễ hiểu, không khiến người bệnh phải công khai lý do đến khám để hỏi đường. Khi không thể giảm rủi ro của một khu vực bằng cách đổi nhãn, cần xem xét kênh gọi riêng hoặc hỗ trợ trực tiếp theo quy trình được duyệt.

## 3. Chia bề mặt hiển thị theo người xem và mục đích

### 3.1. Ma trận nội dung tối thiểu

| Nhóm thông tin | Màn hình/loa công cộng | Màn hình điều phối nhân viên | Kênh cá nhân đã xác thực |
|---|---|---|---|
| Mã gọi tạm thời | Có khi còn hiệu lực hiển thị | Có trong phạm vi công việc được phân công | Chỉ mã của lượt được phép xem |
| Điểm phục vụ | Nhãn trung tính cần thiết | Điểm thực tế, trạng thái điều phối theo nhiệm vụ | Chỉ dẫn cần thiết cho người nhận |
| Họ tên, ngày sinh, mã hồ sơ | Không | Chỉ trường cần thiết cho việc xác minh và khi có quyền phù hợp | Theo quyền của chủ thể/đại diện đã xác minh |
| Điện thoại, địa chỉ, giấy tờ | Không | Không xuất hiện mặc định trên danh sách hàng đợi; mở riêng khi nhiệm vụ cần và được phép | Không đưa vào thông báo ngắn chỉ để gọi lượt |
| Lý do đến khám, chỉ định, kết quả | Không | Không hiện trên bàn điều phối chung; các vai trò chuyên trách truy cập qua chức năng được phân quyền | Theo quyền, phạm vi và trạng thái phát hành phù hợp |
| Số tiền, khoản bảo hiểm, nợ hoặc hoàn | Không | Chỉ vai trò tài chính có nhiệm vụ tương ứng được xem chi tiết | Chỉ dữ liệu thuộc quyền được xem |
| Lý do ưu tiên, nhu cầu hỗ trợ | Không gắn nhãn trên bảng | Chỉ người cần thực hiện hỗ trợ thấy phần cần thiết | Theo lựa chọn kênh và quyền hợp lệ |
| Lịch sử gọi | Không công bố lịch sử dài hạn | Có giới hạn theo công việc và quyền tra cứu | Không hiện dữ liệu người khác |
| Sự cố, lý do hủy hoặc tranh chấp | Chỉ thông báo vận hành trung tính khi cần | Chi tiết tối thiểu theo vai trò | Thông tin riêng cho người liên quan |

“Kênh cá nhân” không tự động là kênh an toàn. Một tin nhắn trên màn hình khóa hoặc điện thoại dùng chung vẫn có thể bị người khác đọc. Việc gửi qua kênh đó cần quy tắc người nhận, quyền đại diện, lựa chọn liên hệ và nội dung thông báo riêng; không lấy việc có số điện thoại trong hồ sơ làm sự đồng ý cho mọi loại thông báo.

### 3.2. Ví dụ bảng công cộng được chấp nhận

```text
KHU CHỜ A

MÃ GỌI       ĐIỂM ĐẾN       HƯỚNG DẪN
Q7M2         Điểm 04        Mời đến
R4N6         Điểm 05        Mời đến

Cần hỗ trợ hoặc chưa nhận ra mã? Vui lòng đến bàn hướng dẫn.
```

Nội dung loa tương ứng: “Mời mã Q7M2 đến Điểm 04.” Không đọc thêm tên, năm sinh, loại dịch vụ hoặc khoản cần nộp. Nếu cần phát âm từng ký tự, cách đọc phải thống nhất với hướng dẫn trên phiếu.

Các dòng sau **không đạt** chính sách giả lập:

```text
Q7M2 - N.T.A. - sinh 1988 - chờ trả kết quả
NB-G001 - Quầy 04 - còn nợ 80.000 đồng
Q7M2 - cần hỗ trợ di chuyển
Q7M2 - mã bảo hiểm BH-G081 - hồ sơ trùng đang xử lý
```

Che bớt họ tên hoặc số thẻ không khắc phục được việc đưa các trường không cần thiết ra công cộng. Trạng thái “có điều chỉnh kết quả”, “chưa đóng tiền”, “đã hoàn tiền” cũng không cần thiết cho hành động đến điểm phục vụ.

### 3.3. Không thu hẹp việc bảo vệ dữ liệu thành thao tác ẩn cột

Yêu cầu BA cần mô tả **tập dữ liệu được phép đi đến kênh công cộng**, không chỉ ảnh chụp giao diện cuối cùng. Nếu thiết bị công cộng nhận toàn bộ hồ sơ rồi mới ẩn tên bằng giao diện, dữ liệu vẫn có thể xuất hiện trong trang lỗi, bộ nhớ tạm, công cụ xem dữ liệu hoặc màn hình sau khi chuyển chế độ.

Đặc tả đầu ra công cộng chỉ cho phép các nhóm trường đã duyệt: mã gọi, nhãn điểm đến, lời hướng dẫn, thời hạn hiệu lực và thông tin phiên bản phục vụ đồng bộ. Những mã sự kiện/phiên bản chỉ phục vụ xử lý nội bộ, không cần in lên màn hình. Trường ngoài danh sách được phép phải bị loại trước khi hình thành nội dung công cộng. Không có cơ chế “thiếu mã thì thay bằng họ tên”.

Đây là yêu cầu kết quả nghiệp vụ để nhóm thiết kế và kiểm thử triển khai, không phải hướng dẫn kết nối một hệ thống y tế thật.

## 4. Vòng đời mã gọi và quy tắc hạn chế liên kết

### 4.1. Phạm vi duy nhất phải viết thành điều kiện

Nếu hai khu vực cùng hiện `Q7M2` trong cùng thời gian mà người bệnh có thể nhìn thấy cả hai, câu “mã không trùng trong một hàng đợi” vẫn chưa đủ. BA phải xác định phạm vi gây nhầm lẫn trên thực địa.

Quy tắc của tình huống học tập:

- Mã duy nhất trong phạm vi cơ sở giả lập K và phiên tiếp nhận còn có khả năng hiển thị/chờ gọi. Không để hai phiếu đang có hiệu lực dùng chung mã trong phạm vi đó.
- Các điểm 04 và 05 dùng chung tập kiểm soát mã để tránh trùng chéo.
- Người bệnh nhận được mã và hướng dẫn đối chiếu riêng sau tiếp nhận, không phải qua một danh sách tên công cộng.
- Giữ mã khi chỉ đổi điểm trong cùng công việc điều phối; cập nhật điểm đến và thu hồi dòng cũ trước khi phát hành dòng thay thế hợp lệ.
- Khi kết thúc công việc hoặc hủy phiếu, mã không còn dùng để gọi mới. Việc còn lưu vết nội bộ không kéo dài quyền hiển thị.
- Không tái cấp mã đã thu hồi trong cùng phiên học tập. Quy tắc tái sử dụng giữa các phiên phải xét dữ liệu chậm, bảng đang mất kết nối và phiếu giấy cũ, không chỉ việc qua nửa đêm.
- Mất phiếu không tự tạo người bệnh hoặc lượt khám mới. Nhân viên có quyền xác minh riêng rồi in lại mã hiện tại hoặc cấp lại theo chính sách có thu hồi mã cũ.

### 4.2. Tách trạng thái công việc khỏi trạng thái công bố

Có ít nhất hai vòng đời:

| Vòng đời | Ví dụ trạng thái | Ý nghĩa |
|---|---|---|
| Công việc hàng đợi | Chờ → Đang gọi → Đã đến → Đang phục vụ → Hoàn tất; có nhánh hủy/chuyển | Điều phối công việc bên trong cơ sở |
| Công bố gọi số | Chưa công bố → Đang hiệu lực → Bị thay thế/Hết hạn/Thu hồi | Quyết định dòng nào được phát lên kênh công cộng |

Hết thời hạn dòng công cộng **không tự động** đánh dấu người bệnh vắng mặt, hủy lịch hẹn hoặc hủy dịch vụ. Đánh dấu đã đến cũng không chứng minh đã hoàn tất xác minh danh tính. Những thay đổi này cần quy tắc nghiệp vụ riêng.

### 4.3. Bộ tham số giả lập để kiểm thử

| Tham số | Giá trị của ví dụ | Ý nghĩa và ranh giới |
|---|---|---|
| Số dòng gọi còn hiệu lực | Tối đa 2 dòng, một dòng cho mỗi điểm 04/05 | Không công bố toàn bộ danh sách chờ |
| Thời hạn một lần công bố | Tối đa 90 giây kể từ lần gọi hợp lệ gần nhất | Có thể thu hồi sớm khi đã đến, hủy hoặc chuyển điểm |
| Ngưỡng dữ liệu không còn đáng tin | Quá 30 giây không có xác nhận đồng bộ hợp lệ | Chuyển bảng sang thông báo tạm ngừng cập nhật; không tiếp tục loa từ dữ liệu cũ |
| Gọi lại | Nhân viên được phân công yêu cầu theo quy trình | Giữ mã; tạo lần gọi có dấu vết; không tự thêm thông tin nhận diện |
| Lưu lịch sử nội bộ | Theo lịch lưu trữ được phê duyệt riêng | Không suy ra từ thời hạn 90 giây của bảng công cộng |

Các giá trị trên giúp bài tập có kết quả xác định. Khi triển khai, cần thử nghiệm với khoảng cách đọc, đường đi và nhu cầu hỗ trợ. Không dùng thời hạn ngắn làm lý do loại người di chuyển chậm khỏi hàng đợi.

## 5. Quyền trên màn hình nhân viên

### 5.1. Quyền truy cập gắn với nhiệm vụ, không chỉ chức danh

Một tài khoản “nhân viên” không mặc nhiên được xem toàn bộ người bệnh trong cơ sở. Cần xem xét đồng thời vai trò, điểm phục vụ được phân công, phiên làm việc, quan hệ công việc với lượt và mục đích truy cập. Quyền điều phối không bao hàm quyền xem kết quả hoặc sửa thanh toán.

| Chủ thể giả lập | Được làm trong phạm vi được giao | Không được mặc định làm |
|---|---|---|
| Thiết bị công cộng | Nhận nội dung gọi số đã lọc và còn hiệu lực | Tra hồ sơ, mở kết quả, tìm người qua mã, xem danh sách đầy đủ |
| Nhân viên điều phối điểm 04 | Xem công việc được giao; gọi/gọi lại; ghi nhận đã đến theo quy trình | Xem chỉ định chi tiết, số thẻ, lý do ưu tiên hoặc điều chỉnh viện phí |
| Nhân viên tiếp nhận | Xác minh riêng, giải quyết mất phiếu và chuyển yêu cầu rà soát lịch/hồ sơ trùng | Tự gộp hồ sơ chỉ vì cùng tên; mở tất cả kết quả |
| Nhân viên thực hiện dịch vụ | Xem thông tin cần thiết của công việc đã được giao qua chức năng chuyên môn được cấp quyền | Dùng quyền đó để xuất chi tiết lên bảng công cộng |
| Thu ngân | Xem nghĩa vụ thanh toán, thu và xử lý yêu cầu hoàn theo thẩm quyền | Gọi tên khoản nợ qua loa; sửa phiên bản kết quả |
| Người hỗ trợ tiếp cận | Nhận điểm đến và hỗ trợ cần thực hiện của lượt được phân công | Xem chẩn đoán, nguyên nhân khuyết tật, dữ liệu tài chính không liên quan |
| Quản trị thiết bị | Kiểm tra tình trạng thiết bị, bố cục và cấu hình được duyệt | Dùng quyền quản trị để đọc hồ sơ người bệnh |
| Người kiểm tra có thẩm quyền | Xem bằng chứng truy cập/thay đổi theo phạm vi kiểm tra | Công bố danh sách người bệnh hoặc lịch sử công khai không giới hạn |

Nếu cùng một người kiêm tiếp nhận và thu ngân, việc kiêm nhiệm phải được cấp và ghi nhận rõ. Không tự cộng dồn mọi quyền chỉ vì nhân viên đang ngồi tại quầy có khả năng xử lý nhiều việc.

[HL7 FHIR R4 Security](https://hl7.org/fhir/R4/security.html) phân biệt xác thực, quyết định quyền truy cập và nhật ký kiểm tra; FHIR không tự thay thế chính sách bảo mật của cơ sở. Ma trận trên là chính sách mô phỏng cần được tổ chức thẩm định trước bất kỳ áp dụng thực tế nào.

### 5.2. Các tình huống BA phải đặt câu hỏi

- Nhân viên đổi từ điểm 04 sang điểm 05 thì danh sách cũ bị đóng và quyền mới có hiệu lực khi nào?
- Khi hết ca hoặc đăng xuất, màn hình còn lưu người bệnh vừa xem không?
- Khi có người ngoài đứng phía sau, bàn nhân viên có tự trở thành màn hình công cộng do hướng đặt không?
- Có được chia sẻ màn hình bàn nhân viên sang TV ở sảnh không? Trong mô hình này: không.
- Ai phê duyệt một cấu hình hiển thị mới, ai kiểm tra và ai có quyền quay lại cấu hình cũ?
- Lỗi quyền trả về thông báo trung tính hay làm lộ người bệnh tồn tại ở khoa/điểm khác?

Màn hình nhân viên cần bố cục hạn chế người ngoài nhìn thấy, khóa khi không có người sử dụng và không để thông báo chứa dữ liệu nhạy cảm bật lên màn hình công cộng. Chế độ bảo trì hoặc trình chiếu minh họa chỉ dùng dữ liệu giả lập; khi khởi động lại, không được khôi phục ảnh chụp phiên làm việc cũ lên TV.

## 6. Luồng nghiệp vụ từ tiếp nhận đến thu hồi hiển thị

```mermaid
flowchart TD
    A[Tiếp nhận và xác minh riêng] --> B[Tạo hoặc xác định đúng công việc hàng đợi]
    B --> C[Cấp mã gọi tạm thời và hướng dẫn riêng]
    C --> D[Nhân viên trong phạm vi được giao chọn gọi]
    D --> E{Quyền và trạng thái công việc hợp lệ?}
    E -->|Không| X[Từ chối và ghi nhận lý do nội bộ]
    E -->|Có| F[Tạo nội dung công cộng theo danh sách trường được phép]
    F --> G{Phiên bản và điểm đến còn hiệu lực?}
    G -->|Không| X
    G -->|Có| H[Hiện mã và điểm đến; phát lời mời tương ứng]
    H --> I{Sự kiện tiếp theo}
    I -->|Đã đến| J[Thu hồi dòng; xác minh tại điểm phục vụ]
    I -->|Hết hạn công bố| K[Ẩn dòng; giữ trạng thái công việc theo quy tắc riêng]
    I -->|Hủy hoặc chuyển điểm| L[Thu hồi phiên bản cũ trước khi phát dòng mới hợp lệ]
    I -->|Dữ liệu không còn tin cậy| M[Ẩn các dòng gọi; hướng dẫn liên hệ bàn hỗ trợ]
    J --> N[Tiếp tục công việc theo quyền và đúng đối tượng]
```

### 6.1. Điều kiện trước khi gọi

Một lần gọi hợp lệ cần có: công việc đang cho phép gọi, điểm phục vụ nhận việc, nhân viên có quyền ở điểm đó, mã còn hiệu lực và không có quyết định hủy/chuyển mới hơn. Với công việc cần xác nhận điều kiện tài chính hoặc hành chính trước phục vụ, điều kiện đó được kiểm tra trong luồng nội bộ. Bảng chỉ biết có được gọi hay không, không cần biết người bệnh nợ bao nhiêu hoặc đang vướng giấy tờ gì.

### 6.2. Xử lý hai người bấm gọi và thông điệp đến chậm

Cùng một phiếu không được bị hai điểm phục vụ nhận xử lý đồng thời. Khi hai nhân viên cùng thao tác, một quyết định điều phối hợp lệ phải được xác nhận; người còn lại thấy trạng thái mới và không phát một lời mời mâu thuẫn.

Mỗi thay đổi công bố cần gắn với một định danh sự kiện nội bộ, phiên bản và thời điểm hiệu lực. Yêu cầu kết quả:

- Nhận lặp cùng một sự kiện không phát loa thêm một lần ngoài chủ đích.
- Thông điệp gọi cũ đến sau sự kiện hủy không làm mã xuất hiện trở lại.
- Chuyển từ điểm 04 sang 05 không để cùng mã dẫn đến hai nơi.
- Sau mất kết nối, lấy lại trạng thái hiện tại; không phát bù toàn bộ các lời gọi đã hết hiệu lực.
- Đồng hồ của thiết bị lệch không tự kéo dài thời hạn công bố; trạng thái có thẩm quyền phải quyết định hiệu lực.

Các điều kiện này là một phần của đúng nghiệp vụ, không chỉ là vấn đề “màn hình chạy chậm”. Sai điểm đến có thể gây nhầm người hoặc khiến nhân viên bỏ qua bước xác minh.

### 6.3. Dấu vết cần có nhưng không phát lại dữ liệu thừa

Ghi nhận tối thiểu theo mục đích kiểm tra: ai hoặc tác nhân nào yêu cầu gọi, phiếu nội bộ liên quan, phiên bản, điểm trước/sau, loại sự kiện, thời điểm, quyết định quyền, kết quả công bố và lý do thay đổi có mã hóa phù hợp. Với đổi chính sách hiển thị, ghi người phê duyệt và phiên bản chính sách.

Không mặc định ghi nguyên họ tên, ngày sinh, kết quả và toàn bộ nội dung màn hình nhân viên vào nhật ký của bảng công cộng. Nhật ký cũng là dữ liệu cần kiểm soát truy cập, có lịch lưu trữ và mục đích sử dụng. Bằng chứng “đã gửi lệnh” khác với “thiết bị đã nhận và hiện đúng phiên bản”; tiêu chí nghiệm thu phải phân biệt hai việc này.

## 7. Tiếp cận được mà không tăng mức công khai

Người khó nghe không nên phải tiết lộ thêm họ tên để được gọi bằng chữ. Người khó nhìn không nên bị gọi to tên hoặc lý do khám để thay thế cho thiết kế thiếu âm thanh. Người không dùng điện thoại vẫn phải có một cách nhận lượt.

### 7.1. Hỗ trợ theo nhu cầu và kênh phù hợp

| Nhu cầu/tình huống | Phương án của mô hình học tập | Cách giữ giới hạn riêng tư |
|---|---|---|
| Không nghe rõ loa | Mã và điểm đến hiện bằng chữ rõ; nhân viên hỗ trợ trực tiếp khi cần | Không thêm tên hoặc lý do khám lên bảng |
| Khó nhìn màn hình | Loa đọc cùng mã/điểm đến; phiếu chữ lớn hoặc người hỗ trợ theo lựa chọn | Không đọc họ tên, thông tin bệnh hay viện phí |
| Khó phân biệt màu | Nhãn chữ “Mời đến” và điểm đến, bố cục ổn định | Không dùng màu như nhãn công khai về nhóm bệnh/ưu tiên |
| Khó di chuyển hoặc cần thêm thời gian | Đường liên hệ hỗ trợ, chỗ chờ phù hợp và quy trình gọi lại | Không tự chuyển vắng mặt khi dòng hết 90 giây |
| Không có điện thoại | Phiếu phù hợp và bàn hướng dẫn | Không bắt buộc mở kênh cá nhân để được phục vụ |
| Cần người đi cùng hỗ trợ | Xác minh quyền/cho phép hỗ trợ tương ứng trước chia sẻ riêng | Người cầm phiếu không mặc nhiên là đại diện được nhận mọi thông tin |
| Không nhận ra ký tự trên phiếu | Nhân viên giải thích riêng, cách đọc và kiểu chữ nhất quán | Không thay mã bằng năm sinh hoặc số điện thoại |

Không hiển thị công khai biểu tượng “khiếm thính”, “khuyết tật”, “cần phiên dịch” hoặc lý do người bệnh được hỗ trợ. Thông tin hỗ trợ chỉ chuyển đến người phải thực hiện phần hỗ trợ đó và không chứa thêm nguyên nhân không cần thiết.

### 7.2. Yêu cầu trình bày cần kiểm chứng tại nơi sử dụng

Chữ, độ tương phản, khoảng cách quan sát, ánh sáng, âm lượng và tốc độ đọc phải được thử bằng tình huống giả lập. Không dựa riêng vào màu, vị trí hoặc âm thanh để truyền ý nghĩa. Tránh hiệu ứng nhấp nháy gây khó chịu và chuyển dòng quá nhanh. Người bệnh phải có cách hỏi lại hoặc được hướng dẫn khi bỏ lỡ lượt gọi.

Các nguyên tắc về không chỉ dùng màu và đặc điểm cảm giác được nêu trong [WCAG 2.2 của W3C](https://www.w3.org/TR/WCAG22/). Với phần mềm không phải web, [WCAG2ICT](https://www.w3.org/TR/wcag2ict-22/) là hướng dẫn diễn giải, không tự đặt ra nghĩa vụ hay chứng nhận cho một bảng gọi số. Bài này dùng các nguồn đó để gợi ý tiêu chí thiết kế; một bảng đọc được chưa đủ để kết luận toàn bộ quy trình đạt WCAG hoặc đã đáp ứng pháp luật.

Ví dụ tiêu chí thực địa của dự án giả lập: người tham gia thử nghiệm nhận đúng mã và điểm đến ở các vị trí chờ đã chọn, cả trong kịch bản không nghe loa và trong kịch bản không nhìn bảng có người hỗ trợ. Ghi rõ kết quả theo từng nhu cầu, không dùng mức hài lòng trung bình để che việc một nhóm hoàn toàn không nhận được lời gọi. Không thu thập hồ sơ bệnh thật cho buổi thử.

## 8. Ví dụ hoàn chỉnh: đặc tả gọi số tại cơ sở giả lập K

### 8.1. Dữ kiện đầu vào

- Người bệnh giả lập `NB-G001` có lịch `LH-G021`; tiếp nhận xác định lượt thực tế `LK-G031`.
- Công việc tiếp nhận `HD-G041` được cấp mã `Q7M2`, ban đầu chờ điểm 04.
- Điểm 04 và 05 thuộc cùng khu vực chờ, cùng áp dụng bảng tối đa hai dòng.
- Nhân viên điều phối `NV-DP04` chỉ có phạm vi điểm 04. Người có thẩm quyền điều chuyển là `NV-DPC`.
- Công bố `CB-01`, phiên bản 1, tạo ở mốc giả lập `T0`; hiệu lực tối đa đến `T0 + 90 giây` nếu chưa bị thu hồi.
- Một phiếu khác `HD-G042` có mã `R4N6`; không có quyền xem hoặc sửa chéo chỉ vì đang xuất hiện cạnh nhau trên bảng. Trong nhánh chuyển tại mục 8.3, công việc này đã hoàn tất, dòng gọi đã được thu hồi và điểm 05 xác nhận có thể nhận công việc mới trước `T0 + 20 giây`.
- Các mốc `T0` là thời gian trong bài tập, không phải thời điểm của người bệnh thật.

### 8.2. Luồng bình thường

1. Tiếp nhận xác minh riêng và đưa phiếu `Q7M2` kèm chỉ dẫn về khu chờ.
2. `NV-DP04` chọn gọi `HD-G041`. Kiểm tra quyền, trạng thái và điểm nhận việc đạt.
3. Bảng hiện `Q7M2 | Điểm 04 | Mời đến`. Loa đọc đúng nội dung này. Không có mã `NB-G001` hoặc `LK-G031` trong nội dung công cộng.
4. Người giữ phiếu đến điểm 04. Nhân viên ghi nhận đã đến và thu hồi dòng công cộng ngay khi sự kiện có hiệu lực.
5. Nhân viên xác minh đúng người theo quy trình riêng trước khi truy cập hoặc thực hiện công việc cần xác minh. Nếu xác minh không khớp, dừng chuyển tiếp và xử lý riêng; không hỏi công khai kết quả hay số tiền để “xác thực nhanh”.
6. Công việc tiếp tục hoặc hoàn tất trong hệ thống có quyền. Không phát lại tên hoặc thông tin kết thúc lên bảng.

### 8.3. Nhánh chuyển điểm và thông điệp đến sai thứ tự

Tại `T0 + 20 giây`, trước khi người bệnh đến, điểm 04 không còn nhận công việc. Điểm 05 đã xác nhận có thể nhận; `NV-DPC` được phép chuyển `HD-G041` sang điểm 05 và yêu cầu lần gọi mới hợp lệ. Phiên bản 2 được công bố tại mốc này có hạn tối đa đến `T0 + 110 giây` nếu chưa bị thu hồi sớm:

| Thứ tự nghiệp vụ | Quyết định đúng | Kết quả công cộng |
|---|---|---|
| Phiên bản 1 gọi điểm 04 | Đang hiệu lực ban đầu | `Q7M2 → Điểm 04` |
| Phiên bản 2 thu hồi/chuyển sang điểm 05 | Phiên bản mới thay thế bản cũ | Bỏ dòng điểm 04; chỉ hiện hướng dẫn hiện hành về điểm 05 |
| Bản sao phiên bản 1 đến muộn | Không còn hiệu lực | Không khôi phục điểm 04, không phát loa cũ |
| Người bệnh đã đến điểm 05 | Thu hồi công bố hiện hành | Không còn dòng `Q7M2` trên bảng |

Cần có cách hướng dẫn người đã rời khu chờ theo lời gọi cũ, chẳng hạn nhân viên tại điểm 04 hướng dẫn riêng đến 05 sau khi kiểm tra phạm vi công việc. Không đọc họ tên qua loa toàn sảnh để tìm người.

### 8.4. Bốn biến cố liên quan nhưng không được làm lộ qua hàng đợi

Các nhánh dưới đây là phép thử độc lập của cùng thiết kế, không cộng dồn số lượt hoặc số tiền giữa các nhánh.

| Biến cố giả lập | Xử lý nội bộ theo quyền | Điều tuyệt đối không suy ra/công bố |
|---|---|---|
| Có thêm lịch `LH-G022` nghi trùng với `LH-G021` cho cùng lần đến | Tiếp nhận rà soát trạng thái, đối tượng và nguồn tạo; không phát thêm phiếu cho cùng một công việc đã xác định; lưu quyết định giữ/hủy lịch theo thẩm quyền | Hai lịch không tự động là hai lượt thực tế; bảng không hiện “đặt trùng lịch” |
| `NB-G001` và `NB-G099` nghi là hồ sơ cùng người | Giữ nguyên tham chiếu chờ rà soát; chỉ gộp khi người có thẩm quyền xác minh và phê duyệt; lưu liên kết cũ/mới, người duyệt và lịch sử; rà lại phiếu còn hoạt động trước điều phối tiếp | Mã giống nhau hoặc cùng tên không đủ để gộp; không công khai quan hệ hồ sơ; gộp hồ sơ không tự gộp mọi lịch/lượt/phiếu |
| Chỉ định `CD-G051` bị hủy trước thực hiện sau khi đã thu tiền | Thu hồi công việc chờ liên quan; xử lý nghĩa vụ và hoàn ở phân hệ tài chính; ghi lý do, người duyệt và giao dịch liên quan | Hủy phiếu không tự hoàn tiền; bảng không hiện “đã thanh toán”, “chờ hoàn” hoặc khoản bảo hiểm |
| Kết quả `KQ-G061` có bản điều chỉnh 2 thay bản 1 | Người có quyền quản lý phiên bản xác định bản được phép phát hành; lưu nguồn gốc, người sửa và lý do; nếu cần lượt nhận mới thì điều phối bằng công việc riêng phù hợp | Gọi số không chứng minh kết quả sẵn sàng; không phát nội dung, lý do sửa hoặc mã phiên bản lên bảng |

Trong nhánh hủy dịch vụ, giả sử giá trị dịch vụ là **200.000 đồng**, người bệnh chịu **80.000 đồng**, bên bảo hiểm dự kiến chịu **120.000 đồng**; đã thu của người bệnh 80.000 đồng, chưa gửi yêu cầu thanh toán cho bảo hiểm. Giả định riêng của bài là hủy trước thực hiện được hoàn toàn bộ, không có phí hủy. Kết quả đối chiếu của nhánh này: nghĩa vụ sau hủy của cả hai bên bằng 0; hoàn người bệnh 80.000 đồng sau phê duyệt; không hoàn 120.000 đồng cho bảo hiểm vì chưa nhận khoản đó. Nếu hoàn chưa chi thì ghi khoản phải trả người bệnh 80.000 đồng, không ghi như đã chi.

Nhân viên điều phối chỉ cần biết công việc đã không còn đủ điều kiện gọi. Thu ngân xem chi tiết số tiền theo quyền; người phê duyệt hoàn xem hồ sơ cần thiết theo thẩm quyền. Không có số tiền nào trong nhánh này đi ra bảng hoặc loa. Việc che dữ liệu tài chính khỏi bảng không được làm mất trách nhiệm theo dõi khoản hoàn trong luồng tài chính.

### 8.5. Sản phẩm đầu ra: bộ tiêu chí chấp nhận của ca mẫu

Bộ đặc tả hoàn chỉnh gồm ma trận ba bề mặt ở mục 3, hai vòng đời và tham số ở mục 4, quyền ở mục 5, luồng ở mục 6 cùng bảng dưới đây. Các ca kiểm thử độc lập đều dùng dữ liệu giả lập; chỉ kiểm chứng trên bản mô phỏng, không gửi thông báo hoặc đưa dữ liệu lên bảng/loa thật.

| Mã | Given — Điều kiện đầu vào | When — Sự kiện | Then — Kết quả nghiệm thu |
|---|---|---|---|
| AC-G01 | `HD-G041` được phép gọi; `NV-DP04` có quyền; điểm 04 nhận việc | Gọi lần đầu tại `T0` | Nội dung nhìn/nghe chỉ là `Q7M2`, `Điểm 04`, lời mời; bản mô phỏng ghi nhận phiên bản 1 và hạn `T0 + 90 giây`, không công bố thông tin nhận diện |
| AC-G02 | Phiên bản 1 đã hiển thị; không có thay đổi trạng thái | Nhận lại chính sự kiện công bố đó | Không thêm dòng và không phát lại loa; hạn cũ không được kéo dài; chỉ một yêu cầu gọi lại có thẩm quyền mới tạo lần gọi mới |
| AC-G03 | Điểm 05 có thể nhận; `NV-DPC` có quyền điều chuyển | Chuyển và gọi hợp lệ tại `T0 + 20 giây`, sau đó bản 1 đến muộn | Chỉ còn `Q7M2` đến điểm 05 theo bản 2; không khôi phục điểm 04; hạn bản 2 tối đa `T0 + 110 giây`; lịch sử cũ chỉ ở vùng có quyền |
| AC-G04 | Bản gọi còn hiệu lực; người cầm phiếu đến điểm hiện hành | Nhân viên ghi nhận đã đến rồi xác minh riêng | Thu hồi dòng công cộng; nếu đúng người mới tiếp tục công việc theo quyền; nếu cầm nhầm phiếu thì dừng chuyển tiếp và hỗ trợ riêng, không tiết lộ dữ liệu của người khác |
| AC-G05 | Một lần gọi ở `T0`; không chuyển/hủy/gọi lại; đồng bộ vẫn hợp lệ | Đến `T0 + 91 giây` | Không còn dòng gọi nhưng công việc chưa tự thành vắng mặt/hủy; nhân viên có thể hỗ trợ và áp dụng chính sách gọi lại; không tự phát sinh hoàn tiền |
| AC-G06 | Lần xác nhận đồng bộ hợp lệ cuối ở `T0`; dòng chưa hết hạn | Đến `T0 + 31 giây` vẫn không có xác nhận mới | Ẩn dòng gọi, dừng loa từ dữ liệu cũ và hiện thông báo trung tính về bàn hỗ trợ; phục hồi chỉ dùng trạng thái hiện hành, không phát bù lịch sử |
| AC-G07 | Người không có điện thoại, khó nghe và đã bỏ lỡ lời mời | Yêu cầu trợ giúp tại bàn hướng dẫn | Hỗ trợ nhận mã/điểm đến bằng phiếu, chữ và người hỗ trợ theo nhu cầu; không yêu cầu mở ứng dụng, không gắn nhãn nhu cầu hỗ trợ lên bảng |
| AC-G08 | Dịch vụ ở nhánh 8.4 đã thu người bệnh 80.000 đồng; chưa nhận bảo hiểm | Hủy hợp lệ trước thực hiện; hoàn chưa chi | Thu hồi công việc chờ; nghĩa vụ người bệnh/bảo hiểm đều 0, đã thu 80.000 đồng, đã hoàn 0, phải trả người bệnh 80.000 đồng; không công bố khoản này và không ghi hoàn bảo hiểm 120.000 đồng |

### 8.6. Vì sao chọn thiết kế này?

1. **Ba bề mặt không phải ba kiểu ẩn cột.** Bảng công cộng chỉ được nhận tập trường cho phép; bàn nhân viên giới hạn theo nhiệm vụ; kênh riêng kiểm tra đúng người nhận và quyền đại diện. Nhờ vậy lỗi bố cục không tự biến thành việc phát toàn bộ hồ sơ ra sảnh.
2. **Tách hai vòng đời để không phạt người cần hỗ trợ.** Hạn 90 giây chỉ giảm thời gian công khai một lời gọi, không phải bằng chứng bỏ lượt. Nhân viên vẫn có thể hỗ trợ hoặc gọi lại theo chính sách mà không hủy lịch hay công việc.
3. **Phiên bản và lần gọi có chủ đích giải quyết hai vấn đề khác nhau.** Phiên bản mới loại bỏ chỉ dẫn cũ; nhận lặp không phải lý do phát loa lại hoặc làm mới hạn. Khi phục hồi sau mất đồng bộ, không tái công bố lịch sử chỉ để khớp số thông điệp.
4. **Nhận lượt không cấp quyền nhận thông tin hay tiền.** Xác minh riêng vẫn cần trước hoạt động tương ứng; thu hồi phiếu chỉ ngăn gọi công việc không còn hợp lệ, còn phê duyệt và chi hoàn phải được đối chiếu trong luồng tài chính riêng.

## 9. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

| Mã | Quy tắc | Ví dụ tiêu chí kiểm chứng bằng dữ liệu giả lập |
|---|---|---|
| HT-01 | Chỉ xuất các trường công cộng được phép | Bản ghi nguồn có tên, số thẻ, chỉ định và công nợ; nội dung cấp cho bảng chỉ còn mã, điểm đến và hướng dẫn hợp lệ cùng thông tin điều khiển cần thiết |
| HT-02 | Mã gọi không là khóa xác thực | Người chỉ biết `Q7M2` không xem được hồ sơ, kết quả hoặc trạng thái tài chính |
| HT-03 | Kiểm tra quyền ở cả xem và thao tác | `NV-DP04` không xem danh sách chi tiết điểm 05 và không chuyển/gọi phiếu ở đó nếu chưa được cấp phạm vi phù hợp |
| HT-04 | Không dùng thông tin nhận diện làm phương án dự phòng | Khi thiếu mã hoặc lỗi cấp mã, bảng không hiện họ tên, mã hồ sơ hay ngày sinh; nhân viên xử lý riêng |
| HT-05 | Chỉ trạng thái hiện hành mới được công bố | Sự kiện cũ sau hủy/chuyển không đưa dòng đã thu hồi lên bảng |
| HT-06 | Hết hạn dòng không hủy công việc | Sau 90 giây không phản hồi, dòng biến mất nhưng không tự tạo trạng thái vắng mặt, hủy lịch hoặc hoàn tiền |
| HT-07 | Đồng bộ loa và bảng theo cùng nội dung hợp lệ | Gọi `Q7M2` đến 05 thì loa không đọc điểm 04 hoặc thông tin khác từ màn hình nhân viên |
| HT-08 | Mất đồng bộ phải có trạng thái an toàn | Sau ngưỡng quá 30 giây của bài, các dòng gọi không còn được trình bày như dữ liệu hiện hành; loa không phát lại dữ liệu cũ |
| HT-09 | Có lối hỗ trợ không dùng điện thoại | Người không dùng ứng dụng vẫn nhận đúng lượt qua phiếu, bảng/loa và bàn hỗ trợ; không phải công khai dữ liệu cá nhân để thay thế |
| HT-10 | Không để phân hệ khác ghi đè ý nghĩa hàng đợi | Hủy dịch vụ thu hồi đúng công việc nhưng không ghi “đã hoàn”; bản kết quả điều chỉnh không tự hiện trên bảng |
| HT-11 | Thay đổi cấu hình có thẩm quyền và dấu vết | Không thể tự bật cột họ tên hoặc đổi bảng sang nội dung nhân viên bằng quyền điều phối thông thường |
| HT-12 | Không công bố lịch sử sau khi khởi động lại | Mở lại bảng hoặc phục hồi kết nối không hiện ảnh cũ chứa dòng hết hạn, không phát toàn bộ lịch sử loa |

Tiêu chí nên nêu cả kết quả được phép và kết quả bị cấm. “Màn hình hiện đúng số” không đủ nếu màn hình đồng thời nhận thêm toàn bộ hồ sơ hoặc phát âm thanh lộ tên.

## 10. Ngoại lệ và cách xử lý không mở rộng dữ liệu công khai

| Ngoại lệ | Hành vi nghiệp vụ mong đợi | Bằng chứng cần giữ trong phạm vi có quyền |
|---|---|---|
| Người cầm nhầm phiếu đến quầy | Xác minh riêng; không giao dữ liệu/dịch vụ chỉ theo mã; hỗ trợ xác định đúng lượt | Kết quả xử lý sai phiếu, không phát tán thông tin người còn lại |
| Mất phiếu | Tiếp nhận xác minh riêng; in lại hoặc cấp lại có thu hồi theo chính sách | Quan hệ mã cũ/mới và người thao tác |
| Hai phiếu cùng mã trong phạm vi đang hiển thị | Dừng công bố mã gây nhầm, xử lý từng người riêng; không tự thêm năm sinh để phân biệt | Sự cố cấp mã, công việc bị ảnh hưởng và quyết định khắc phục |
| Người không nhận ra ký tự | Giải thích riêng và hỗ trợ tiếp cận; điều chỉnh mẫu ký tự cho những lần cấp sau theo quy trình | Phản hồi thiết kế, tránh thu thêm dữ liệu cá nhân không cần |
| Người được gọi không đến | Áp dụng chính sách gọi lại/chờ hỗ trợ đã duyệt; không đọc to tên để tìm | Các lần gọi có chủ đích và kết quả nội bộ |
| Màn hình hết hạn nhưng loa còn hoạt động | Dừng phát lời gọi không còn được xác nhận hợp lệ; điều phối qua quy trình dự phòng | Kênh nào lỗi, mốc phát hiện, thời gian khôi phục |
| Thiết bị gắn nhầm khu vực | Tạm ngừng hiển thị gọi số cho đến khi xác minh cấu hình; không hiển thị thử bằng dữ liệu thật | Cấu hình khu vực trước/sau, người xác nhận |
| Yêu cầu “đưa tên lên cho dễ gọi” | Không sửa trực tiếp chính sách; ghi nhận lý do và đề xuất phương án hỗ trợ kín đáo | Yêu cầu thay đổi và quyết định của người có thẩm quyền |
| Người đứng ngoài yêu cầu tra mã trên TV | Không cung cấp bảng ánh xạ sang danh tính; chuyển đến điểm hỗ trợ phù hợp nếu có công việc chính đáng | Chỉ ghi nhận khi quy trình có yêu cầu, không thu dữ liệu tùy tiện |

Quy trình dự phòng cũng chịu cùng giới hạn dữ liệu. Một tờ giấy dán tên ở sảnh hay một nhân viên dùng loa cầm tay đọc cả tên và loại dịch vụ không phải phương án thay thế đạt yêu cầu của mô hình này. Có thể dùng phiếu mã tạm và hướng dẫn trực tiếp, đồng thời đối soát trạng thái khi hệ thống phục hồi để tránh gọi trùng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ bỏ cột họ tên khỏi bản vẽ | Luồng dữ liệu, loa và màn hình lỗi vẫn có thể chứa tên | Lập ma trận trường theo kênh và kiểm tra nội dung đầu ra, lỗi, bộ nhớ tạm, bản xem trước |
| Dùng bốn số cuối điện thoại làm mã | Mã vẫn gắn với định danh và dễ trùng | Cấp bí danh tạm độc lập, mô tả phạm vi duy nhất và vòng đời |
| Cho rằng biết số là đúng người | Người khác có thể nhìn/chụp phiếu rồi nhận nhầm thông tin hoặc tiền hoàn | Tách nhận lượt khỏi xác minh và cấp quyền nhận thông tin; sai phiếu phải dừng chuyển tiếp và xử lý riêng |
| Che tên nhưng ghi tên dịch vụ nhạy cảm | Điểm đến vẫn gợi ra thông tin | Đánh giá cả nhãn điểm, khu vực và tuyến di chuyển; cung cấp hướng dẫn riêng khi cần |
| Ghi “nhân viên được xem tất cả” | Bỏ qua nhiệm vụ và phân công nên nhân viên điều phối có thể thấy kết quả hoặc tài chính ngoài trách nhiệm | Tách quyền xem, gọi, chuyển, xác minh, tài chính, kết quả và kiểm tra; kiểm thử tài khoản chỉ được phân công điểm 04 bị từ chối tại 05 |
| Loa gọi tên khi bảng bị hỏng | Chuyển rò rỉ từ kênh nhìn sang kênh nghe | Dùng cùng nội dung tối thiểu và quy trình dự phòng được duyệt |
| Hết 90 giây tự bỏ lượt | Gây bất lợi cho người cần thêm thời gian; lẫn hai vòng đời | Chỉ hết hạn công bố; xử lý lượt theo chính sách riêng có hỗ trợ |
| Đổi điểm nhưng giữ dòng cũ cho “tiện theo dõi” | Một mã trỏ đến hai nơi, dễ phục vụ nhầm | Thu hồi bản cũ; lưu lịch sử trong vùng có quyền |
| Coi đồng bộ xuống TV là bằng chứng đã phục vụ | Nhầm sự kiện trình bày với sự kiện nghiệp vụ | Định nghĩa riêng đã gửi, đã hiển thị, đã đến, đã xác minh và đã phục vụ |
| Lưu ảnh màn hình thật để minh họa yêu cầu | Có thể giữ cả dữ liệu không cần thiết của người bệnh | Dùng bộ dữ liệu giả lập và bản mô phỏng đã kiểm tra |

## Bài thực hành

### Bài tập 1: Rút gọn mẫu hiển thị

Một nhóm đề xuất dòng công cộng sau, tất cả dữ liệu trong bài là giả lập:

```text
Q7M2 | N.T.A. | 1988 | NB-G001 | Dịch vụ X | Điểm 04 | còn nợ 80.000
```

Hãy viết lại nội dung phù hợp chính sách của bài. Với từng trường bị bỏ, nêu nơi nào có thể cần dùng, vai trò nào được xem và liệu trường đó có thực sự cần cho nhiệm vụ gọi số hay không. Đánh giá cả lời loa, không chỉ dòng chữ.

### Bài tập 2: Tách hai vòng đời

Dòng `Q7M2` cho công việc liên quan lịch `LH-G021` được gọi ở `T0`, hạn công bố tối đa 90 giây; chưa có xác nhận đã đến. Không có mất kết nối, gọi lại hay sự kiện chuyển/hủy. Tại `T0 + 91 giây`, xác định:

1. Dòng công cộng còn hiện không?
2. Có được tự hủy `LH-G021` hoặc đánh dấu vắng mặt không?
3. Nhân viên cần kiểm tra và làm gì nếu người bệnh cần thêm thời gian di chuyển?

### Bài tập 3: Phân tích quyền và sự kiện đến muộn

`NV-DP04` chỉ có quyền tại điểm 04 nhưng cố gọi phiếu của điểm 05. Ở một công việc khác, nhân viên điều chuyển có quyền chuyển `HD-G041` từ 04 sang 05 sau khi điểm 05 nhận việc. Công bố bản 2 đã có hiệu lực, rồi bản gọi cũ tại 04 đến thiết bị sau bản chuyển.

Hãy lập bảng gồm thao tác, quyền cần có, quyết định chấp nhận/từ chối, nội dung công cộng được phép và dấu vết nội bộ. Thiết kế thêm một tình huống gọi lặp để chứng minh thiết bị không phát lại loa chỉ do nhận cùng sự kiện hai lần.

### Bài tập 4: Hỗ trợ tiếp cận và trách nhiệm tài chính

Trong hai nhánh độc lập:

- Một người không có điện thoại và khó nghe loa bỏ lỡ dòng gọi.
- Dịch vụ giả lập 200.000 đồng bị hủy hợp lệ trước thực hiện, không phí hủy: người bệnh chịu 80.000 đồng, bảo hiểm dự kiến 120.000 đồng; đã thu người bệnh 80.000 đồng, chưa gửi yêu cầu cho bảo hiểm, chưa nhận tiền bảo hiểm; khoản hoàn người bệnh chưa chi.

Với nhánh thứ nhất, đề xuất cách nhận lượt mà không thêm tên hoặc lý do hỗ trợ lên bảng. Với nhánh thứ hai, nêu trạng thái công việc chờ, nghĩa vụ người bệnh, phần dự kiến của bảo hiểm, khoản đã thu và khoản còn phải hoàn. Chỉ rõ nhân viên điều phối thấy gì và thu ngân thấy gì. Không trộn khoản hoàn của nhánh thứ hai với lịch sử gọi của nhánh thứ nhất.

### Hồ sơ đầu ra người học cần chuẩn bị

- Ma trận trường dữ liệu theo kênh, mục đích và vai trò.
- Mô tả vòng đời mã và vòng đời công bố, có nhánh hết hạn/chuyển/hủy.
- Bảng quyền theo nhiệm vụ và phạm vi phân công.
- Bộ tiêu chí chấp nhận cho luồng thường, mất đồng bộ, sai phiếu, lịch trùng, hồ sơ trùng, hủy đã thu tiền và điều chỉnh kết quả.
- Kịch bản kiểm chứng tiếp cận bằng dữ liệu giả lập, bao gồm trường hợp không có điện thoại.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài tập 1.** Dòng phù hợp là `Q7M2 | Điểm 04 | Mời đến`; loa chỉ đọc “Mời mã Q7M2 đến Điểm 04”. Mã và điểm đến đủ để điều phối, không xác thực danh tính. Phân loại các trường bị bỏ:

| Trường | Nơi/vai trò có thể cần theo nhiệm vụ | Vì sao bỏ khỏi công cộng? |
|---|---|---|
| `N.T.A.`, `1988`, `NB-G001` | Chức năng xác minh riêng của tiếp nhận/nhân viên được giao; chỉ các trường thực sự cần và có quyền | Có thể nhận diện hoặc liên kết đến hồ sơ, không cần cho lời gọi |
| `Dịch vụ X` | Nhân viên thực hiện dịch vụ được giao qua chức năng chuyên trách; kênh riêng nếu đúng phạm vi người nhận | Tiết lộ mục đích đến cơ sở, không cần trên bàn điều phối chung |
| `còn nợ 80.000` | Thu ngân có trách nhiệm xem chi tiết; người bệnh/đại diện hợp lệ xem khoản thuộc quyền | Công nợ không phải lời hướng dẫn đến điểm phục vụ |

Điều phối viên chỉ cần trạng thái đủ điều kiện gọi; không vì phải bỏ trường khỏi TV mà cấp thêm quyền cho toàn bộ nhân viên. Không dùng thông báo màn hình khóa để thay bảng công cộng bằng cùng nội dung nhạy cảm.

**Bài tập 2.** (1) Không còn dòng vì đã quá hạn 90 giây. (2) Không tự hủy lịch hoặc đánh dấu vắng mặt: hết hạn công bố không phải thay đổi công việc. (3) Nhân viên kiểm tra trạng thái hiện hành và nhu cầu hỗ trợ trong phạm vi được giao, hỗ trợ di chuyển hoặc gọi lại theo chính sách. Lần gọi lại có chủ đích được ghi riêng, không tăng hạn do nhận lặp sự kiện; không đưa lý do hỗ trợ ra công cộng.

**Bài tập 3.** Bảng kết quả tối thiểu:

| Thao tác | Quyền cần có và quyết định | Công cộng được phép | Dấu vết nội bộ |
|---|---|---|---|
| `NV-DP04` gọi phiếu điểm 05 | Cần phạm vi điểm 05; từ chối vì chưa có | Không phát sinh lời gọi; lỗi không lộ chi tiết phiếu điểm 05 | Tác nhân, yêu cầu, quyết định từ chối và lý do theo quyền kiểm tra |
| Chuyển `HD-G041` sang 05 | Có quyền chuyển, trạng thái hợp lệ, 05 nhận việc; chấp nhận | Thu hồi dòng 04; chỉ công bố 05 nếu lần gọi mới cũng hợp lệ | Người chuyển, phiếu, điểm cũ/mới, bản 2 và kết quả công bố |
| Bản 1 đến sau bản 2 | Không còn là trạng thái hiện hành; không chấp nhận khôi phục | Không hiện 04, không phát loa cũ | Bản cũ bị bỏ và trạng thái có thẩm quyền đang áp dụng |
| Nhận sự kiện `CB-G02` bản 2 hai lần | Cùng một lần gọi, không phải yêu cầu gọi lại | Chỉ một dòng, một lần phát loa; hạn không đổi | Nhận lặp được nhận diện, không tạo lượt hay lần gọi mới |

Có thể kiểm chứng bằng hai bản sao cùng định danh `CB-G02`: kết quả quan sát vẫn một lần loa. Sau đó tạo một yêu cầu gọi lại mới hợp lệ để chứng minh hệ thống phân biệt gọi lại có chủ đích với giao nhận lặp.

**Bài tập 4.** Nhánh tiếp cận: cấp/giải thích phiếu rõ, dùng bảng chữ và bàn hướng dẫn hoặc người hỗ trợ theo lựa chọn; chỉ trao đổi riêng mã/điểm đến cần thiết. Không ép dùng điện thoại, không gắn nhãn khó nghe lên bảng. Hết hạn dòng không tự bỏ lượt nên vẫn có đường hỗ trợ và gọi lại.

Nhánh tài chính: thu hồi công việc chờ liên quan dịch vụ đã hủy; nghĩa vụ sau hủy của người bệnh = 0, bảo hiểm = 0; đã thu người bệnh = 80.000 đồng; đã chi hoàn = 0; phải trả người bệnh = 80.000 đồng; tiền bảo hiểm đã nhận = 0 nên không có khoản hoàn bảo hiểm. Số 120.000 đồng chỉ là phần dự kiến trước hủy, không phải tiền đã nhận. Điều phối chỉ thấy công việc không còn đủ điều kiện gọi; thu ngân có quyền thấy khoản thu và yêu cầu hoàn, người phê duyệt xử lý theo thẩm quyền. Chỉ khi có giao dịch chi hoàn được xác nhận mới giảm khoản phải trả; không cộng tiền với nhánh hỗ trợ tiếp cận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã gọi ngẫu nhiên vẫn chưa phải dữ liệu vô danh hoàn toàn?
2. Hồ sơ người bệnh, lịch hẹn và phiếu hàng đợi khác nhau thế nào khi một người có hai lịch nghi trùng?
3. Khi dòng gọi hết hạn, vì sao trạng thái “đã đến”, “đã xác minh” và “đã phục vụ” vẫn cần bằng chứng riêng?
4. Vì sao che họ tên trên giao diện không đủ nếu thiết bị công cộng vẫn nhận toàn bộ hồ sơ?
5. Có thể dùng cùng mã công cộng để mở kết quả trên một đường dẫn riêng không? Giải thích điều kiện truy cập.
6. Vì sao hỗ trợ tiếp cận phải có cả kênh thay thế lẫn giới hạn chia sẻ dữ liệu?
7. Bằng chứng “đã gửi công bố” khác gì bằng chứng “thiết bị đã hiển thị đúng” và có chứng minh người bệnh đã nhận dịch vụ không?

<details>
<summary>Đáp án gợi ý cho 7 câu tự kiểm tra</summary>

1. Người quan sát có thể gắn mã với người đứng dậy hoặc với một khu vực nhạy cảm. Mã chỉ giảm công khai định danh; vẫn cần giới hạn thời gian, phạm vi và quyền truy cập bảng ánh xạ.
2. Hồ sơ gắn với một người, lịch hẹn là kế hoạch và phiếu hàng đợi điều phối một công việc. Hai lịch nghi trùng cần rà soát, không tự chứng minh hai lần đến và không được tự cấp hai phiếu cho cùng công việc đã xác định.
3. Hết hạn chỉ thay đổi công bố. Đã đến là sự kiện tiếp nhận tại điểm, xác minh là kiểm tra đúng người theo quy trình riêng, còn đã phục vụ là kết quả xử lý công việc; không sự kiện trình bày nào thay cho ba bằng chứng đó.
4. Dữ liệu còn có thể lộ qua lỗi, bộ nhớ tạm hoặc chuyển chế độ dù cột đã ẩn. Phải loại trường ngoài tập cho phép trước khi hình thành nội dung công cộng và kiểm tra cả loa, không chỉ ảnh giao diện.
5. Không được dùng việc biết mã làm quyền đọc kết quả. Kênh riêng phải xác thực chủ thể/đại diện, kiểm tra phạm vi được xem và trạng thái phát hành; mã chỉ có thể hỗ trợ tìm đúng công việc trong phạm vi đã được cấp quyền.
6. Chỉ có loa hoặc chỉ có ứng dụng sẽ bỏ sót một số người; thêm tên/lý do hỗ trợ lên bảng lại tăng công khai. Phiếu, chữ, âm thanh và người hỗ trợ phải phối hợp theo nhu cầu, chia sẻ riêng đúng phần cần để hỗ trợ.
7. Đã gửi mới là bằng chứng bên phát; thiết bị có thể mất kết nối hoặc giữ bản cũ. Cần xác nhận nhận/hiển thị đúng phiên bản và điểm đến; ngay cả hiển thị đúng cũng không chứng minh đúng người đã đến, đã xác minh hay đã phục vụ.

</details>

## Checklist trước khi xuất bản

- [ ] Ma trận nêu rõ ba bề mặt công cộng/nhân viên/cá nhân đã xác thực và trường bị cấm ở mỗi bề mặt.
- [ ] Bản mô phỏng bảng và loa chỉ nhận mã tạm, điểm trung tính, lời mời hợp lệ; không nhận trường hồ sơ ngoài danh sách cho phép.
- [ ] Mã không suy từ định danh; hai phiếu đang hiệu lực không trùng mã trong phạm vi cơ sở K; mã không mở được hồ sơ hay kết quả.
- [ ] Tài khoản chỉ có quyền điểm 04 bị từ chối xem/gọi/chuyển ngoài phạm vi; quyền tài chính và kết quả không được cộng mặc định.
- [ ] Kiểm chứng dòng bị thu hồi khi đã đến/hủy/chuyển, hết tối đa 90 giây nhưng không tự hủy lịch hay bỏ lượt.
- [ ] Ca chuyển 04 sang 05 không còn hai điểm đến cho cùng mã; nhận bản cũ/lặp không khôi phục dòng hoặc phát lại loa.
- [ ] Quá 30 giây thiếu xác nhận đồng bộ, bản mô phỏng ẩn dòng gọi và dừng loa cũ; khởi động/phục hồi không công bố lịch sử.
- [ ] Ca sai phiếu hoặc mất phiếu chuyển sang xác minh riêng, không dùng họ tên/định danh làm nội dung dự phòng công khai.
- [ ] Có kết quả thử tiếp cận bằng dữ liệu giả lập cho người không có điện thoại, khó nghe, khó nhìn và cần thêm thời gian; không gắn nhãn nhu cầu lên bảng.
- [ ] Ca lịch trùng/hồ sơ trùng có quyết định theo thẩm quyền và dấu vết; không tự gộp theo tên/mã và không làm lộ liên kết hồ sơ.
- [ ] Ca hủy đã thu tiền đối chiếu đúng khoản phải trả; ca điều chỉnh kết quả giữ bản cũ/mới, quyền phát hành; không công bố số tiền hoặc phiên bản kết quả.
- [ ] Minh họa, bài tập, nhật ký kiểm chứng chỉ dùng dữ liệu giả lập; bốn nguồn chính thức có mô tả phạm vi, không gán 90/30 giây thành quy định chuẩn.

## Tài liệu tham khảo

1. [HL7 FHIR R4, Administration Module](https://hl7.org/fhir/R4/administration-module.html): tham chiếu phân biệt dữ liệu hành chính người bệnh, lịch hẹn, lượt tương tác và các đối tượng liên quan. Không lấy mã gọi trong bài làm định danh người bệnh chuẩn.
2. [HL7 FHIR R4, Security](https://hl7.org/fhir/R4/security.html): tham chiếu các khía cạnh xác thực, phân quyền và dấu vết kiểm tra. Không suy ra rằng dùng FHIR tự động đáp ứng mọi yêu cầu riêng tư.
3. [W3C, Web Content Accessibility Guidelines 2.2](https://www.w3.org/TR/WCAG22/): tham chiếu nguyên tắc tiếp cận cho nội dung web, đặc biệt việc không dựa riêng vào màu hoặc đặc điểm cảm giác.
4. [W3C, WCAG2ICT](https://www.w3.org/TR/wcag2ict-22/): hướng dẫn tham khảo cho tài liệu/phần mềm không phải web; đây là tài liệu hướng dẫn, không phải một chứng nhận của màn hình gọi số.

Các quy tắc mã tạm, trường công cộng, thời hạn 90 giây và ngưỡng đồng bộ 30 giây trong bài là **quyết định của tình huống BA giả lập**, không phải các giá trị được trích từ những tiêu chuẩn trên. Khi đưa vào dự án thật, cần chủ sở hữu nghiệp vụ, bộ phận bảo vệ dữ liệu, phụ trách tiếp cận và nhóm triển khai xác nhận theo bối cảnh áp dụng.
