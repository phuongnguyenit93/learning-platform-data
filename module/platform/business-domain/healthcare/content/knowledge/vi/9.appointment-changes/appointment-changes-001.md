# Đổi giờ hẹn và bảo toàn lịch sử khung giờ trước đó

> **Trọng tâm bài học:** Đổi giờ là chuyển phương án phục vụ của cùng một nhu cầu, đồng thời giữ được dấu vết giờ cũ, nguồn lực và phần tiền từng bên chịu. **Nguyên tắc cốt lõi:** Chỉ chuyển khi phương án mới đủ điều kiện; không thả suất cũ trước khi có bảo đảm chuyển đổi, không biến phiên bản lịch thành nhu cầu hoặc lượt phục vụ mới.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt nhu cầu, lịch có hiệu lực, phiên bản, phân bổ nguồn lực và lượt phục vụ bằng số đếm của một ca đổi giờ.
2. Thiết kế dấu vết trước/sau, múi giờ, căn cứ chính sách, chấp thuận và người thực hiện để tái hiện lịch tại một thời điểm.
3. Kiểm chứng thứ tự giữ mới, cam kết, chuyển phiên bản và giải phóng cũ trong nhánh thành công, hết hạn và tranh chấp phiên bản.
4. Tính riêng nghĩa vụ, tiền đã nhận, còn phải thu và phải hoàn theo từng bên mà không thu trùng khi đổi lịch.
5. Viết tiêu chí nghiệm thu cho xử lý lặp, thông báo thất bại và báo cáo lịch sử không đếm trùng nhu cầu.

## 1. Phạm vi nghiệp vụ

Đổi giờ hẹn là thay thế phương án thời gian của **một nhu cầu đặt hẹn đang tồn tại**, không phải âm thầm xóa lịch cũ rồi tạo một nhu cầu mới. Người tiếp nhận cần biết lịch nào hiện có hiệu lực; người đối soát cần biết ai đổi, đổi từ đâu sang đâu, dựa trên chính sách nào và có phát sinh thu hoặc hoàn tiền hay không.

Trong bài này, cơ sở y tế, con người, mã định danh, mức tiền, thời điểm và chính sách đều là giả lập. Nội dung chỉ mô tả vận hành đặt lịch, phân quyền, lưu vết và đối soát; không hướng dẫn chẩn đoán hoặc điều trị. Các thời hạn giữ chỗ và cách xử lý tài chính dưới đây là quy ước của tình huống học tập, không phải quy định áp dụng chung cho cơ sở y tế.

Ba yêu cầu phải đồng thời được bảo vệ:

1. Không làm mất suất cũ khi phương án mới chưa được bảo đảm theo chính sách.
2. Không xác nhận lịch mới vượt năng lực hoặc thiếu một nguồn lực bắt buộc.
3. Không biến lịch sử đổi giờ thành hai lượt nhu cầu, hai lượt đến hay hai khoản thu độc lập.

## 2. Phân biệt những đối tượng không được nhập làm một

| Đối tượng | Vai trò trong đổi giờ | Điều không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Xác định người được đặt hẹn, dùng mã hồ sơ được kiểm soát | Đổi giờ không tạo hoặc gộp hồ sơ người bệnh |
| Lịch hẹn | Đại diện nhu cầu đến theo một phương án được chấp thuận | Lịch hẹn chưa phải lượt đã đến thực tế |
| Phiên bản lịch hẹn | Ghi nhận nội dung lịch ở từng lần thay đổi | Phiên bản cũ không phải một nhu cầu mới |
| Khung giờ và phân bổ nguồn lực | Xác định khoảng thời gian, địa điểm và số đơn vị năng lực cần dùng | Một giờ bắt đầu phù hợp chưa đủ để chứng minh đủ toàn bộ nguồn lực |
| Yêu cầu đổi giờ | Theo dõi đề nghị, người yêu cầu, phê duyệt và kết quả | Yêu cầu thất bại không đồng nghĩa lịch hẹn bị hủy |
| Lượt khám/lượt phục vụ | Ghi nhận hoạt động tiếp nhận, phục vụ thực tế | Không tự chuyển ngày của lượt đã phát sinh chỉ vì lịch hẹn đổi |
| Chỉ định dịch vụ | Theo dõi yêu cầu thực hiện dịch vụ theo quy trình riêng | Không tự hủy, tạo lại hoặc đổi người chịu tiền khi đổi giờ |
| Kết quả | Ghi nhận đầu ra có phiên bản và nguồn gốc | Không sửa nội dung hoặc thời điểm kết quả để khớp lịch hẹn mới |
| Chứng từ thu, hoàn và công nợ | Giữ dấu tiền đã thu, đã hoàn và nghĩa vụ từng bên | Không thu lại toàn bộ chỉ vì có phiên bản lịch mới |

Bài sử dụng một mã lịch hẹn ổn định, kèm các phiên bản tăng dần. Nếu một hệ thống bắt buộc tạo mã lịch hẹn mới khi đổi giờ, cần thêm mã nhu cầu gốc và quan hệ `thay thế / được thay thế bởi`; chỉ một lịch trong chuỗi được tính là phương án có hiệu lực. Không trộn hai cách nhận diện mà thiếu quy tắc báo cáo.

## 3. Lưu lịch sử bằng phiên bản, không bằng ghi đè

### 3.1. Lịch hiện tại và lịch tại một thời điểm

Giả sử lịch `LH-270415-021` có phiên bản 1 lúc 08:30–09:00 ngày 15/04/2027, sau đó được đổi sang 09:30–10:00 ngày 16/04/2027 ở phiên bản 2.

- Màn hình tiếp nhận mặc định hiển thị phiên bản 2 sau khi đổi thành công.
- Tra cứu lịch sử vẫn thấy đầy đủ phiên bản 1 cùng lý do hết hiệu lực.
- Báo cáo lập tại thời điểm trước giao dịch đổi giờ có thể tái hiện phương án cũ.
- Lần giữ chỗ mới không thành công nằm trong lịch sử yêu cầu đổi, không được trình bày thành một lần đổi lịch thành công.

Cần phân biệt **giờ dự kiến phục vụ** với **thời điểm ghi nhận thay đổi**. Ví dụ, giao dịch được ghi nhận ngày 14/04 nhưng tác động tới suất ngày 15/04 và 16/04. Nếu chỉ lưu một trường ngày, không thể giải thích biến động năng lực và yêu cầu đổi.

### 3.2. Dữ liệu tối thiểu để truy vết

| Nhóm | Dữ liệu cần giữ | Mục đích |
|---|---|---|
| Định danh | Mã lịch hẹn, mã nhu cầu gốc, mã yêu cầu đổi | Theo dõi một nhu cầu xuyên suốt nhiều lần thử |
| Phiên bản | Số phiên bản, phiên bản trước, phiên bản đang có hiệu lực | Tránh dùng phương án cũ làm dữ liệu hiện tại |
| Trước và sau | Bắt đầu/kết thúc, múi giờ, cơ sở, dịch vụ, nguồn lực, số đơn vị | Biết cụ thể điều gì đã đổi |
| Hiệu lực | Thời điểm có hiệu lực, thời điểm hết hiệu lực, trạng thái thay thế | Tái hiện lịch tại một thời điểm |
| Trách nhiệm | Người đề nghị, người thao tác, người phê duyệt, vai trò | Phân biệt người yêu cầu và người có quyền quyết định |
| Căn cứ | Lý do có mã, diễn giải cần thiết, phiên bản chính sách, chấp thuận | Kiểm tra giao dịch theo đúng điều kiện lúc thực hiện |
| Giữ chỗ | Mã giữ chỗ, tài nguyên đã giữ, hạn hiệu lực, kết quả cam kết | Chứng minh phương án mới thực sự được bảo đảm |
| Tài chính | Báo giá trước/sau, phân bổ từng bên, khoản thu/hoàn liên quan | Không mất dấu tiền khi đổi phiên bản |
| Thông báo | Phiên bản được thông báo, người nhận hợp lệ, kết quả gửi | Không nhầm gửi thành công với giao dịch thành công |

Nhật ký cần ghi cả hành động bị từ chối và kết quả, với nội dung vừa đủ phục vụ kiểm tra. Không đưa toàn bộ dữ liệu hồ sơ người bệnh vào lý do đổi giờ, nhật ký kỹ thuật hoặc tin nhắn.

## 4. Điều kiện trước khi cho đổi giờ

Không phải lịch nào cũng được đổi qua cùng một đường xử lý. Cần chốt các điều kiện sau với bộ phận vận hành trước khi thiết kế màn hình và quy trình.

### 4.1. Điều kiện của lịch hiện tại

- Lịch còn hiệu lực, đúng người, đúng dịch vụ và đúng phiên bản mà nhân viên đang xem.
- Chưa bị giao dịch khác đổi hoặc hủy trong lúc thao tác.
- Nằm trong khoảng được phép đổi theo chính sách giả lập của cơ sở.
- Không có hạn chế vận hành chưa xử lý, như đã bắt đầu lượt phục vụ hoặc đã thực hiện một phần dịch vụ gắn với lịch.
- Người thao tác có quyền với cả nơi đi và nơi đến nếu phạm vi thay đổi có nhiều cơ sở.

Nếu đã tiếp nhận, không tự đưa lượt đang diễn ra về trạng thái chưa đến. Nếu đã thực hiện một phần dịch vụ, chuyển sang quy trình ngoại lệ có người chịu trách nhiệm; lịch hẹn không được dùng để xóa dấu hoạt động đã xảy ra.

### 4.2. Điều kiện của phương án mới

Phải kiểm tra cả khoảng thời gian và toàn bộ tập nguồn lực cần thiết: năng lực phục vụ, phòng/quầy, nhân sự hoặc thiết bị đã được quy ước cho dịch vụ. Không kết luận còn chỗ chỉ từ một ô lịch trống.

Ngoài năng lực, kiểm tra:

- Xung đột với lịch đang có của cùng người bệnh và khoảng di chuyển nếu cơ sở có quy định.
- Điều kiện tiếp nhận dịch vụ và các phụ thuộc về lịch; vấn đề cần chuyên môn được chuyển đến người có trách nhiệm, không để nhân viên đặt lịch tự quyết.
- Khung hoạt động của cơ sở, thời lượng và các khoảng chặn nguồn lực theo cấu hình.
- Điều kiện tài chính, đơn vị thanh toán, hiệu lực cam kết của bên trả thay tại thời điểm mới nếu có.
- Sự chấp thuận của người có quyền đại diện và thay đổi chi phí cần xác nhận.

Lịch cũ của chính giao dịch được nhận diện là đối tượng sắp thay thế, không bị coi như một lịch độc lập gây trùng với chính nó. Tuy nhiên, ngoại lệ này chỉ áp dụng đúng mã lịch/phiên bản đang đổi; không bỏ qua lịch khác của cùng người bệnh.

## 5. Giữ chỗ mới trước, thay phương án có kiểm soát

### 5.1. Bất biến nghiệp vụ

> Không giải phóng suất cũ chỉ vì đã tìm thấy một giờ trống hoặc gửi đề nghị giữ chỗ. Phải có bằng chứng đủ nguồn lực mới đã được giữ hoặc cam kết, còn hiệu lực và đúng chính sách; việc chuyển hiệu lực và giải phóng suất cũ phải được điều phối để không tạo khoảng mất chỗ.

Trong quy trình giả lập của bài, **giữ chỗ tạm chưa đủ để thả suất cũ**. Chỉ khi giữ chỗ còn hạn được chuyển thành phân bổ đã cam kết và phiên bản mới có hiệu lực, suất cũ mới được giải phóng. Một cơ sở chọn cơ chế khác phải xác định rõ mức bảo đảm tương đương, người phê duyệt và cách khôi phục, không được mặc định “giữ tạm là chắc chắn”.

Trong lúc đổi, có thể thấy suất cũ đang chiếm dụng và suất mới đang được giữ tạm. Đây là **hai bộ phân bổ năng lực trong giai đoạn chuyển đổi cho một nhu cầu**, không phải hai lịch hẹn hiệu lực; mỗi bộ có thể gồm nhiều loại nguồn lực. Báo cáo năng lực phải thể hiện riêng phần giữ tạm để không vô tình bán vượt, còn báo cáo nhu cầu vẫn tính một.

### 5.2. Luồng đề xuất

```mermaid
flowchart TD
    A["Đọc lịch hiện tại và phiên bản"] --> B{"Đúng quyền và được đổi?"}
    B -- Không --> X["Từ chối yêu cầu; giữ nguyên lịch cũ"]
    B -- Có --> C["Chọn phương án mới; kiểm tra đủ nguồn lực và phụ thuộc"]
    C --> D{"Giữ đủ chỗ mới thành công?"}
    D -- Không --> P["Thu hồi phần giữ mới nếu có"]
    P --> X
    D -- Có --> E["Giữ suất cũ; ghi hạn giữ chỗ mới"]
    E --> F["Chốt báo giá, phân bổ trả tiền và chấp thuận"]
    F --> G{"Còn hạn, đủ quyền và phiên bản cũ chưa đổi?"}
    G -- Không --> H["Nhả giữ tạm mới; giữ lịch cũ nếu còn hiệu lực"]
    G -- Có --> I["Cam kết nguồn lực mới và chuyển hiệu lực phiên bản"]
    I --> J{"Có xác nhận hoàn tất giao dịch?"}
    J -- Chưa rõ --> K["Đối soát giao dịch; không khẳng định thành công/thất bại"]
    J -- Có --> L["Giải phóng suất cũ đúng một lần"]
    L --> M["Đối soát thu/hoàn; thông báo phương án hiệu lực"]
    K --> N["Xác định trạng thái thực tế và xử lý ngoại lệ"]
```

Các hộp cam kết mới, chuyển phiên bản và giải phóng cũ là một cụm chuyển đổi nghiệp vụ có kiểm soát, không phải ba thao tác độc lập để nhân viên tự bấm tùy thứ tự. Nếu nền tảng hỗ trợ giao dịch nguyên khối, chúng có cùng kết quả: hoàn tất cả cụm hoặc giữ nguyên trước giao dịch. Nếu nhiều hệ thống tham gia, phải có trạng thái chuyển tiếp, bằng chứng xác nhận và trách nhiệm xử lý bù rõ ràng.

### 5.3. Khi nhiều hệ thống cùng tham gia

Ví dụ hệ thống đặt lịch và hệ thống điều phối nguồn lực không hoàn tất đồng thời:

1. Tạo mã yêu cầu đổi duy nhất, gắn phiên bản cũ và phương án mới.
2. Giữ đủ toàn bộ nguồn lực mới; thiếu một nguồn lực thì không coi giữ thành công.
3. Chốt điều kiện cần thiết khi giữ còn hạn. Nếu cần thêm thời gian, gia hạn phải được xác nhận lại, không tự kéo dài bằng đồng hồ trên màn hình.
4. Yêu cầu cam kết mới; lưu xác nhận có thể tra cứu lại.
5. Chuyển hiệu lực lịch hẹn và kết thúc phân bổ cũ theo quy trình điều phối.
6. Nếu bước sau chưa rõ kết quả, đặt yêu cầu vào hàng đợi đối soát, khóa thao tác xung đột phù hợp và tra cứu bằng mã yêu cầu. Không lặp lại bằng một mã mới chỉ vì hết thời gian chờ.

Nếu cam kết mới đã có nhưng chuyển phiên bản thất bại, không tự thả suất cũ rồi báo xong. Người phụ trách cần xác định có thể hoàn tất chuyển đổi hay phải hủy cam kết mới để giữ lịch cũ. Nếu lịch mới đã có hiệu lực nhưng giải phóng suất cũ chậm, đánh dấu phân bổ cũ chờ giải phóng và xử lý lại đúng mã; không gọi đó là hai nhu cầu. Thông tin người bệnh được nhận phải dựa trên trạng thái có hiệu lực đã xác minh.

## 6. Trạng thái, quyền hạn và trách nhiệm

### 6.1. Đừng dùng một trạng thái cho mọi đối tượng

| Đối tượng | Trạng thái minh họa | Ý nghĩa |
|---|---|---|
| Yêu cầu đổi | Đề nghị, đang giữ mới, chờ chấp thuận, đang chuyển, hoàn tất, thất bại, cần đối soát | Tiến độ của thao tác đổi |
| Phiên bản lịch | Có hiệu lực, được thay thế | Phương án được phép dùng để tiếp nhận |
| Phân bổ nguồn lực | Giữ tạm, cam kết, chờ giải phóng, đã giải phóng, hết hạn | Tác động lên năng lực |
| Thông báo | Chờ gửi, đã gửi, thất bại | Tình trạng liên lạc, không quyết định hiệu lực lịch |
| Điều chỉnh tài chính | Chờ xác nhận, chờ thu/hoàn, đã đối soát, ngoại lệ | Tình trạng nghĩa vụ tiền |

Khi giữ mới hết hạn trước cam kết, yêu cầu đổi thất bại và lịch cũ vẫn có hiệu lực, trừ khi một giao dịch hợp lệ khác đã thay đổi nó. Không cập nhật trạng thái lịch thành “hủy” chỉ để biểu thị yêu cầu đổi thất bại.

### 6.2. Phân quyền theo hành động

- **Người bệnh/người đại diện được xác minh:** đề nghị và chấp thuận phương án trong phạm vi được phép; chỉ xem lịch thuộc quyền của mình.
- **Nhân viên đặt lịch:** kiểm tra điều kiện, giữ chỗ và thực hiện đổi trong quyền được giao. Không tự miễn phí, sửa giá hoặc bỏ kiểm tra năng lực.
- **Điều phối phụ trách:** giải quyết ngoại lệ về nguồn lực, thời hạn hoặc cơ sở theo thẩm quyền; quyết định phải có lý do và căn cứ, không sửa xóa lịch sử.
- **Nhân viên tài chính:** xác nhận khoản chênh lệch và thực hiện thu/hoàn theo quyền; không cần xem nội dung kết quả để đối soát lịch.
- **Người kiểm tra vận hành:** xem diễn biến và bằng chứng cần thiết, không mặc định có quyền xem mọi dữ liệu người bệnh.

Phê duyệt ngoại lệ không biến nguồn lực không tồn tại thành có chỗ. Nếu được tổ chức thêm năng lực, phải ghi nhận nguồn lực và thẩm quyền tạo năng lực trước khi cam kết lịch.

## 7. Sản phẩm mẫu: đổi thành công mà không mất suất và không thu trùng

### 7.1. Dữ kiện giả lập

Tất cả thời điểm sau dùng múi giờ `Asia/Ho_Chi_Minh` (UTC+07:00).

| Mục | Giá trị |
|---|---|
| Hồ sơ | `NB-GD-041`, chỉ dùng mã giả lập |
| Nhu cầu/lịch hẹn | `NC-021` / `LH-270415-021` |
| Phiên bản hiện tại | `v1`, 08:30–09:00 ngày 15/04/2027, cơ sở A |
| Phương án xin đổi | 09:30–10:00 ngày 16/04/2027, cùng cơ sở và dịch vụ `SV-17` |
| Nguồn lực bắt buộc | 1 quầy/phòng, 1 nhân sự, 1 thiết bị phù hợp cấu hình dịch vụ, cùng đủ 30 phút |
| Chính sách giả lập | Không thu phí đổi; được đổi trước hạn cấu hình; giữ mới 120 giây; chỉ nhả cũ khi chuyển thành công |
| Tổng giá dịch vụ | 600.000 đồng |
| Phần người bệnh chịu | 200.000 đồng, đã thu theo `PT-021` |
| Phần bên trả thay chịu | 400.000 đồng, chưa thu, cam kết giả lập còn phù hợp sau kiểm tra |
| Phát sinh khác | Chưa tiếp nhận, chưa thực hiện dịch vụ, không có xung đột lịch khác |

Phần 400.000 đồng là trách nhiệm thanh toán theo thỏa thuận giả lập trong bài, không phải quyền lợi bảo hiểm được khẳng định cho một trường hợp thực tế.

### 7.2. Nhật ký diễn biến

| Thời điểm ngày 14/04/2027 | Diễn biến | Lịch có hiệu lực | Tác động năng lực |
|---|---|---|---|
| 10:00:00 | Nhân viên đọc `v1`, tạo yêu cầu `DG-021` | `v1` | Suất cũ vẫn cam kết |
| 10:00:10 | Giữ đủ nguồn lực mới, mã `GC-021`, hạn 10:02:10 | `v1` | Cũ cam kết, mới giữ tạm |
| 10:00:30 | Người bệnh chấp thuận giờ mới; kiểm tra lại phần từng bên trả, không chênh lệch | `v1` | Chưa thả nguồn lực cũ |
| 10:00:40 | Kiểm tra phiên bản, quyền, hạn giữ; cam kết mới và chuyển hiệu lực sang `v2`; giải phóng cũ trong cụm chuyển đổi | `v2` | Mới cam kết, cũ giải phóng |
| 10:00:45 | Lập thông báo phiên bản `v2`, gắn `DG-021`; đối soát chứng từ | `v2` | Không tạo phân bổ thứ ba |

Lịch sử `v1` vẫn giữ giờ cũ, dấu thay thế bởi `v2` và mã yêu cầu đổi. Lịch sử không phải một ô lịch cũ vẫn mở để tiếp nhận. Tại quầy, nhân viên nhìn thấy lịch `v2`; có thể xem dấu “đã đổi từ 15/04” nếu được cấp quyền.

### 7.3. Kết quả tiền sau khi đổi

Không có thay đổi dịch vụ hoặc giá nên:

- Tổng nghĩa vụ vẫn là 600.000 đồng = 200.000 người bệnh + 400.000 bên trả thay.
- Đã thu vẫn là 200.000 đồng theo chứng từ cũ; không tạo khoản thu 200.000 đồng lần hai.
- Còn phải thu vẫn là 400.000 đồng từ bên trả thay.
- Phát sinh thu thêm = 0; phát sinh hoàn = 0.

Chứng từ gắn nhu cầu/lịch hẹn ổn định và dấu giao dịch cần thiết. Không sửa nội dung chứng từ gốc thành một giao dịch thu mới; nếu cần điều chỉnh chứng từ, dùng nghiệp vụ điều chỉnh riêng có liên kết và quyền phê duyệt.

### 7.4. Nếu giữ mới hết hạn

Giả sử người bệnh chưa chấp thuận tới sau 10:02:10 và chưa có cam kết mới:

- `GC-021` hết hạn; không được dùng nó để xác nhận `v2`.
- `v1` tiếp tục có hiệu lực; không mất suất ngày 15/04.
- Muốn tiếp tục phải kiểm tra và giữ lại nguồn lực mới, không hứa rằng giờ vừa chọn vẫn còn.
- Ghi kết quả yêu cầu đổi là thất bại/hết hạn theo quy ước; không ghi một lần đổi thành công.
- Không thu thêm hoặc hoàn chỉ vì có một lần thử đổi thất bại.

### 7.5. Bộ tiêu chí nghiệm thu và lý do thiết kế

Sản phẩm đầu ra của ca thành công là lịch `LH-270415-021/v2` có hiệu lực lúc 10:00:40 ngày 14/04/2027 cho giờ phục vụ 09:30–10:00 ngày 16/04/2027, liên kết `NC-021`, `v1` và `DG-021`. `v1` giữ nguyên giờ cũ trong lịch sử, không còn được tiếp nhận. Bộ phân bổ mới cam kết đúng **1 phòng/quầy + 1 nhân sự + 1 thiết bị** trong cùng 30 phút; bộ cũ đã giải phóng. Đây là ba loại nguồn lực cho một suất phục vụ của một nhu cầu, không phải ba lượt. Hồ sơ `NB-GD-041` không thay đổi; chưa sinh lượt thực tế, chỉ định hay kết quả chỉ vì đổi lịch. Chứng từ `PT-021` vẫn ghi nhận 200.000 đồng đã thu; 400.000 đồng bên trả thay chưa nộp được theo dõi riêng.

| Mã | Given — dữ kiện trước | When — hành động | Then — kết quả cần kiểm chứng |
|---|---|---|---|
| AC-01 | `v1` còn hiệu lực; người thao tác đủ quyền; `GC-021` còn hạn và đủ ba loại nguồn lực | Xác nhận `DG-021` sau chấp thuận | Chỉ `v2` có hiệu lực; `v1` được lưu dấu thay thế; bộ mới cam kết, bộ cũ giải phóng; không có khoảng thả cũ trước bảo đảm mới |
| AC-02 | Giữ mới chưa cam kết đã hết hạn lúc 10:02:10; không có giao dịch khác đổi lịch | Xác nhận sau hạn | Không tạo `v2` có hiệu lực; giữ cũ ở `v1`; ghi thất bại và không thu/hoàn |
| AC-03 | `DG-021` đã hoàn tất | Gửi lại cùng yêu cầu do bấm hai lần | Trả lại cùng kết quả; không thêm phiên bản, phân bổ hay khoản thu/hoàn |
| AC-04 | Một giao dịch khác đã chuyển `v1` sang `v2` | Xác nhận đề nghị vẫn kỳ vọng `v1` | Từ chối thay đổi cũ, thu hồi giữ tạm riêng của đề nghị đó; không ghi đè `v2` hoặc tự tạo `v3` |
| AC-05 | Chuyển thành công, dịch vụ và phân bổ tiền không thay đổi | Đối soát `PT-021` | Nghĩa vụ 600.000 = 200.000 người bệnh + 400.000 bên trả thay; đã thu 200.000; còn thu bên trả thay 400.000; thu thêm/hoàn đều 0 |
| AC-06 | `v2` hiệu lực nhưng thông báo mới gửi thất bại | Quầy tiếp nhận tra lịch | Hiển thị `v2`; tạo việc liên hệ lại đúng quyền, không đảo về `v1`; nhắc hẹn cũ còn chờ bị vô hiệu |
| AC-07 | Cụm chuyển đổi bị mất phản hồi | Nhân viên muốn thử lại | Tra cứu `DG-021` và đối soát xác nhận nguồn lực/phiên bản trước; không tự kết luận thất bại, nhả cũ hoặc tạo yêu cầu mới |

Ba quyết định thiết kế cần giải thích được:

1. **Định danh nhu cầu ổn định, phiên bản riêng:** giữ cùng `NC-021` để nối lịch sử và tài chính; `v1`/`v2` cho biết phương án nào có hiệu lực. Nhờ vậy báo cáo vẫn là một nhu cầu, một lịch hiện tại, hai phiên bản và không có lượt thực tế.
2. **Giữ có hạn và kiểm tra phiên bản ngay khi chuyển:** hạn giữ ngăn chiếm chỗ vô thời hạn; kiểm tra phiên bản chặn nhân viên dùng dữ liệu cũ ghi đè thay đổi của người khác. Điều kiện này phải được thực thi tại điểm chốt, không chỉ lúc mở màn hình.
3. **Tách hiệu lực lịch khỏi tiền và liên lạc:** lịch sử chứng từ không được tái tạo khi có phiên bản mới; thông báo thất bại được theo dõi riêng để không gây hủy hoặc thu lần hai cho một giao dịch đã thành công.

Đối chiếu chuẩn: [HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html) phân biệt đặt hẹn với Encounter và lưu ý giờ hiển thị còn trống chưa bảo đảm đặt được. [Slot](https://hl7.org/fhir/R4/slot.html) mô tả khoảng thời gian và trạng thái chiếm dụng, không tự chứng minh đủ mọi nguồn lực. [FHIR RESTful API](https://hl7.org/fhir/R4/http.html) cung cấp cơ chế đọc phiên bản, lịch sử và cập nhật có kiểm tra phiên bản khi máy chủ hỗ trợ. Việc chọn một mã nhu cầu, hạn giữ 120 giây và thứ tự chuyển đổi ở đây là **thiết kế vận hành của bài**, không phải chính sách bắt buộc do FHIR quy định. Phiên bản nghiệp vụ `v1`/`v2` cũng không mặc định trùng với `meta.versionId` kỹ thuật: một thay đổi hành chính khác có thể tạo phiên bản tài nguyên nhưng chưa phải một lần đổi giờ hoàn tất.

## 8. Khi đổi giờ làm thay đổi nghĩa vụ tiền

Thay đổi giờ có thể kéo theo điều kiện giá hoặc cam kết thanh toán khác trong chính sách cụ thể. Không mặc định đổi giờ luôn miễn phí, cũng không mặc định người bệnh phải chịu mọi chênh lệch.

Ví dụ độc lập, vẫn giả lập: trước đổi tổng nghĩa vụ là 600.000 đồng, người bệnh 200.000 và bên trả thay 400.000. Theo phương án mới đã được duyệt, tổng nghĩa vụ là 560.000 đồng, người bệnh 160.000 và bên trả thay vẫn 400.000. Người bệnh đã nộp 200.000 đồng nên có 40.000 đồng cần hoàn sau khi giao dịch đổi được xác nhận thành công và đủ điều kiện hoàn.

| Khoản | Trước | Sau khi đổi thành công |
|---|---:|---:|
| Tổng nghĩa vụ | 600.000 | 560.000 |
| Người bệnh chịu | 200.000 | 160.000 |
| Bên trả thay chịu | 400.000 | 400.000 |
| Tiền người bệnh đã nộp | 200.000 | Giữ dấu đã nộp 200.000 |
| Phải hoàn người bệnh | 0 | 40.000 |
| Thực nhận ròng từ người bệnh | 200.000 | 160.000 sau khi hoàn thực tế |

Chưa hoàn thực tế thì vẫn phải trình bày 200.000 đã nhận và 40.000 phải hoàn, không ghi tiền ròng như đã chi. Khoản 400.000 của bên trả thay vẫn chưa thu; không được lẫn với tiền cơ sở đã nhận.

Cần xác định trước:

1. Ai được chốt báo giá mới và căn cứ chia phần từng bên?
2. Có yêu cầu thu chênh lệch trước khi chuyển lịch không? Nếu có, tiền đang chờ xử lý phải được theo dõi riêng; đổi thất bại thì hoàn/giải tỏa theo chính sách, không nhận là doanh thu mới.
3. Nếu lịch đổi thành công nhưng hoàn tiền thất bại, ai theo dõi khoản phải hoàn và hạn xử lý? Không tự đảo lịch để che lỗi tài chính.
4. Nếu cam kết bên trả thay không còn hiệu lực ở ngày mới, ai xác nhận phương án thay thế? Không tự chuyển toàn bộ phần đó sang người bệnh mà thiếu chấp thuận.
5. Nếu dịch vụ đã thực hiện một phần, khoản nào được phép điều chỉnh? Chuyển người có thẩm quyền, không xóa dấu thực hiện hoặc sửa kết quả.

Tình huống giảm giá ở mục này là một nhánh độc lập, không cộng với tình huống giữ nguyên giá ở mục 7.

## 9. Thông báo, nhắc hẹn và vận hành tại quầy

Thông báo đổi giờ phải dựa trên phiên bản đã có hiệu lực, nêu rõ thời gian mới, cơ sở và hướng dẫn vận hành cần thiết. Kênh và người nhận phải được xác minh theo quyền liên hệ; không đưa thông tin kết quả hoặc lý do nhạy cảm không cần thiết vào tin nhắn.

- Khi mới giữ tạm, màn hình phải nói “chờ xác nhận”, không nói “đã đổi thành công”.
- Sau khi chuyển thành công, vô hiệu nhắc hẹn cũ còn chờ, tạo nhắc hẹn cho phiên bản mới. Mỗi nhắc hẹn gắn số phiên bản để không gửi lại thông tin đã bị thay thế.
- Tin nhắn cũ đã được gửi không thể coi là đã thu hồi. Nếu có nguy cơ hiểu nhầm, gửi thông tin thay thế rõ ràng theo kênh được phép.
- Gửi thất bại không làm lịch mới tự biến mất. Đưa vào danh sách cần liên hệ lại theo quyền, đồng thời quầy tiếp nhận vẫn dùng phương án hiệu lực.
- Người bệnh đến theo giờ cũ cần được hỗ trợ tra cứu diễn biến và lựa chọn phục vụ hợp lệ, không tự phục hồi lịch cũ đã giải phóng nếu suất đó đã cấp cho người khác.

Khi nhân viên nhìn thấy hai phiên bản, giao diện phải phân biệt “lịch hiện tại” và “lịch sử”, không để hai nút tiếp nhận đồng thời cho cùng một nhu cầu.

## 10. Báo cáo: không đếm hai nhu cầu vì hai phiên bản

### 10.1. Mỗi chỉ tiêu cần xác định đơn vị đếm

| Chỉ tiêu | Đơn vị đếm đúng trong ví dụ | Giá trị sau đổi thành công |
|---|---|---:|
| Nhu cầu đang hoạt động | Mã nhu cầu gốc có phương án hiệu lực | 1 |
| Lịch hiện tại | Một phương án có hiệu lực của nhu cầu | 1 |
| Phiên bản đã lưu | Bản ghi lịch sử | 2 |
| Giao dịch đổi hoàn tất | Mã yêu cầu đổi có kết quả hoàn tất | 1 |
| Lượt phục vụ đã diễn ra | Mã lượt thực tế được ghi nhận | 0 |
| Giữ tạm còn hiệu lực | Mã giữ tạm chưa kết thúc | 0 sau hoàn tất |
| Tiền đã nhận trong nhánh giữ nguyên giá | Giao dịch thu thành công, không đếm số phiên bản lịch | 200.000 đồng |

Một nhu cầu có ba lần giữ mới thất bại rồi một lần đổi thành công vẫn là một nhu cầu; có thể có bốn yêu cầu đổi và chỉ một lần đổi hoàn tất tùy quy ước mã yêu cầu. Không lấy số dòng nhật ký làm số lịch hẹn.

### 10.2. Phân biệt lịch sử theo ngày và ảnh chụp hiện tại

Sau đổi thành công:

- Ở báo cáo **lịch hiện tại theo ngày phục vụ**, nhu cầu ra khỏi ngày 15/04 và xuất hiện ở ngày 16/04.
- Ở báo cáo **đề nghị tạo mới theo ngày ghi nhận ban đầu**, vẫn là một nhu cầu của ngày tạo ban đầu, không biến thành một nhu cầu mới ngày 14/04.
- Ở báo cáo **biến động lịch ngày 14/04**, có một lần đổi thành công với chiều ra khỏi khung cũ và vào khung mới. Hai chiều biến động không phải hai nhu cầu.
- Ở báo cáo **năng lực tại thời điểm đang giữ**, suất cũ cam kết và suất mới giữ tạm đều được hiển thị theo loại chiếm dụng, tránh cấp chỗ trùng. Chỉ tiêu nhu cầu và chỉ tiêu phân bổ phải tách biệt.
- Ở báo cáo **không đến**, không đánh dấu phiên bản cũ là không đến vì người bệnh không xuất hiện ở giờ đã được thay thế.

Nếu báo cáo dùng mã lịch mới khi đổi, phải quy về cùng mã nhu cầu gốc trước khi tính nhu cầu. Báo cáo tổng nhiều ngày không cộng số phiên bản từng ngày rồi gọi đó là số người hay số nhu cầu duy nhất.

## 11. Ngoại lệ cần mô tả trong yêu cầu nghiệp vụ

| Ngoại lệ | Cách xử lý cần thống nhất | Dấu vết phải giữ |
|---|---|---|
| Hai nhân viên cùng đổi một lịch | Chỉ giao dịch dựa trên phiên bản hiện tại được chuyển; giao dịch còn lại phải đọc lại và xác nhận phương án | Phiên bản kỳ vọng/thực tế, yêu cầu thắng và yêu cầu bị từ chối |
| Nhiều người cùng chọn suất cuối | Chỉ xác nhận khi giữ/cam kết nguồn lực hợp lệ; các yêu cầu thua không làm mất lịch cũ | Mã giữ, hạn, nguồn lực, kết quả |
| Chỉ giữ được phòng nhưng không giữ được nhân sự | Chưa đủ điều kiện đổi; giải phóng phần giữ mới và giữ lịch cũ | Nguồn lực thiếu và phần giữ đã thu hồi |
| Người dùng bấm xác nhận hai lần | Cùng một mã yêu cầu chỉ có một kết quả và một lần điều chỉnh tiền | Mã chống xử lý lặp và kết quả dùng lại |
| Mất kết nối sau xác nhận | Tra cứu giao dịch; không mặc định thất bại, không hứa giữ cả hai lịch | Mốc xử lý cuối và kết quả đối soát |
| Lịch cũ vừa bị hủy bởi thao tác hợp lệ khác | Không phục hồi từ bản sao màn hình; đọc trạng thái thực tế và xử lý theo quyền | Liên kết giao dịch hủy, lý do từ chối đổi |
| Đổi giờ nhưng cùng khoảng chiếm dụng một phần | Xử lý phần giao nhau như chuyển phân bổ của cùng nhu cầu, không tăng giả tạo năng lực | Khoảng trước/sau và cách phân bổ được xác nhận |
| Đề nghị giữ nguyên toàn bộ thông tin | Trả lại lịch hiện tại; không tạo phiên bản/thu phí không cần thiết | Kết quả không thay đổi nếu cần kiểm tra |
| Thông báo mới thất bại | Lịch vẫn có hiệu lực; chuyển việc liên hệ lại | Phiên bản, người nhận được phép, trạng thái gửi |
| Hoàn tiền chậm | Theo dõi nghĩa vụ hoàn riêng, không xóa khoản đã thu | Chứng từ gốc, điều chỉnh, trạng thái hoàn |

Các ngoại lệ phải có người chịu trách nhiệm và đường xử lý rõ ràng. Một trạng thái “lỗi” chung không đủ để biết nên giữ lịch nào, nhả nguồn lực nào hoặc trả tiền cho ai.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Ghi đè giờ của `v1` bằng giờ mới, không lưu bản trước | Coi đổi giờ là sửa một trường; không giải thích được người bệnh nhận nhắc hẹn cũ hay ai đã đổi | Giữ bản trước, bản sau và thời điểm chuyển; Sai: chỉ có 16/04 → Đúng: `v1` ngày 15/04 được `v2` ngày 16/04 thay thế, gắn `DG-021` |
| Nhả suất cũ ngay khi ô mới hiện còn trống | Nhầm tìm kiếm với cam kết; có thể mất cũ và không giành được mới | Chỉ nhả trong cụm chuyển đổi đã kiểm chứng đủ nguồn lực; giữ mới hết hạn thì giữ `v1` nếu chưa có giao dịch khác thay đổi |
| Chỉ kiểm tra phòng, bỏ qua nhân sự hoặc thiết bị | Tưởng một ô lịch biểu diễn mọi năng lực; lịch xác nhận nhưng không đủ điều kiện phục vụ | Đối chiếu đúng số đơn vị và khoảng chiếm dụng của từng nguồn lực bắt buộc, thu hồi phần giữ mới nếu không đủ trọn bộ |
| Bấm lại sau hết thời gian chờ bằng mã mới | Nhầm không có phản hồi với thất bại; có thể đổi hai lần hoặc thu hai lần | Tra mã yêu cầu cũ và trạng thái thực tế trước; lặp cùng yêu cầu phải trả cùng kết quả, việc cần đối soát có người phụ trách |
| Thu lại 200.000 đồng vì chuyển từ `v1` sang `v2` | Gắn tiền với số phiên bản thay vì nghĩa vụ và chứng từ; người bệnh trả trùng | Giữ `PT-021`, đối chiếu 200.000 người bệnh đã nộp và 400.000 bên trả thay chưa nộp; nhánh giữ nguyên giá có thu thêm = 0 |
| Ghi nhận đã hoàn 40.000 đồng dù lệnh hoàn thất bại | Gộp nghĩa vụ phải hoàn và dòng tiền; báo cáo tiền ròng thấp hơn tiền thực nhận | Chưa chi thì trình bày đã nhận 200.000 và phải hoàn 40.000; chỉ ghi ròng 160.000 khi hoàn thực tế, liên kết chứng từ hoàn với khoản thu |
| Đếm `v1` và `v2` thành hai nhu cầu, hoặc gắn không đến cho `v1` | Báo cáo đếm dòng phiên bản thay vì mã nhu cầu và hiệu lực; thổi phồng lịch và tỷ lệ không đến | Tách chỉ tiêu: 1 nhu cầu, 1 lịch hiện tại, 2 phiên bản, 0 lượt; lọc lịch đã được thay thế khỏi danh sách cần tiếp nhận/không đến |
| Đảo lịch về `v1` khi gửi thông báo thất bại | Dùng trạng thái liên lạc quyết định trạng thái lịch; suất cũ có thể đã giao cho người khác | Giữ `v2` đã xác nhận; tạo việc liên hệ lại và đánh dấu phiên bản thông báo, không phục hồi cũ khi chưa kiểm tra năng lực và quyền |

## Bài thực hành

Các bài dưới đây độc lập; mọi mã, tiền và chính sách đều giả lập. Thời gian dùng `Asia/Ho_Chi_Minh`; không cộng dữ liệu các bài với nhau.

### Bài 1 — Phân biệt số đếm sau đổi giờ

**Đầu vào:** `NC-101` có một lịch `LH-101/v1` lúc 08:00–08:30 ngày 20/04/2027. Một yêu cầu hợp lệ đã đổi sang `v2` lúc 10:00–10:30 cùng ngày; toàn bộ bộ nguồn lực mới đã cam kết, bộ cũ đã nhả; không còn giữ tạm. Chưa tiếp nhận và chưa thực hiện dịch vụ. Nghĩa vụ 300.000 đồng do người bệnh chịu toàn bộ, đã nộp đủ; không phí đổi, không thay đổi giá.

**Đầu ra:** Lập bảng số nhu cầu, lịch hiện tại, phiên bản đã lưu, lần đổi hoàn tất, lượt thực tế, giữ tạm còn hiệu lực, tiền đã thu, còn phải thu, thu thêm và hoàn. Nêu dòng lịch nào được dùng ở quầy và vì sao bản lịch sử không được coi là một suất phục vụ còn mở.

### Bài 2 — Không đủ nguồn lực và hết hạn giữ

**Đầu vào:** `LH-102/v1` đang cam kết đủ nguồn lực cho 09:00–09:30 ngày 21/04/2027. Mỗi phương án mới cần 1 phòng, 1 nhân sự, 1 thiết bị đủ 30 phút. Lúc 15:00 ngày 19/04, yêu cầu `DG-102` thử đổi sang 10:00–10:30 ngày 21/04 nhưng chỉ giữ được phòng và thiết bị; nhân sự không còn. Lúc 15:05, sau khi đã thu hồi phần giữ thiếu, một yêu cầu mới `DG-103` giữ đủ phương án 11:00–11:30 cùng ngày, hạn 15:07:00; tới 15:07:05 mới chấp thuận, chưa có cam kết mới. Không giao dịch khác thay đổi lịch. Chính sách chỉ nhả cũ sau chuyển thành công; không có thu/hoàn vì các lần thử đổi.

**Đầu ra:** Với từng yêu cầu, ghi quyết định, cách xử lý giữ mới và lịch có hiệu lực; nêu tổng số lần đổi thành công. Viết hai tiêu chí Given–When–Then riêng cho thiếu nhân sự và hết hạn, đồng thời chỉ ra dữ liệu cần ghi để kiểm tra lại.

### Bài 3 — Đổi thành công nhưng hoàn tiền chưa xong

**Đầu vào:** `NC-103` đổi thành công một lần; nghĩa vụ trước đổi là 720.000 đồng = người bệnh 240.000 + bên trả thay 480.000. Người bệnh đã nộp đủ 240.000 đồng theo `PT-103`; bên trả thay chưa nộp. Giá mới đã được chấp thuận là 680.000 đồng = người bệnh 200.000 + bên trả thay 480.000. Không có khoản phí khác. Một điều chỉnh hoàn 40.000 đồng đã được duyệt nhưng lệnh hoàn đầu tiên thất bại; lần xử lý lại sau đó hoàn đúng 40.000 đồng, có xác nhận chi thành công.

**Đầu ra:** Lập bảng ở hai mốc “sau thất bại” và “sau hoàn thành công”, gồm nghĩa vụ từng bên, tiền người bệnh đã nộp ban đầu, tiền đã hoàn thực tế, khoản còn phải hoàn, thực nhận ròng và công nợ bên trả thay. Viết ba quy tắc liên kết chứng từ, chống hoàn lặp và người chịu trách nhiệm khi hoàn lỗi; giải thích vì sao không đảo lịch đã đổi thành công.

### Bài 4 — Tổng hợp: tranh chấp phiên bản và thông báo lỗi

**Đầu vào:** Dùng riêng tình huống giữ nguyên giá ở mục 7. Nhân viên A và B cùng đọc `v1`. A giữ đủ phương án 09:30 ngày 16/04; B giữ đủ phương án 10:30 cùng ngày. A chuyển thành công sang `v2`. Sau đó B bấm xác nhận dựa trên `v1`. Tin nhắn thông báo của A gửi thất bại. Không có phát sinh thu hoặc hoàn.

**Đầu ra:** Viết quyết định và bằng chứng nghiệm thu cho bốn yêu cầu:

1. Với B, lịch nào có hiệu lực và giữ chỗ nào phải được xử lý? B có được tự tạo `v3` không?
2. Tin nhắn thất bại có làm `v2` mất hiệu lực không? Người có trách nhiệm cần làm gì?
3. Nêu các con số phải có sau khi mọi giữ tạm thừa đã được giải phóng: nhu cầu, lịch hiện tại, phiên bản, lần đổi thành công, lượt thực tế, tiền đã thu và còn phải thu.
4. Chỉ ra dữ liệu giúp người kiểm tra giải thích vì sao B không được đổi và vì sao không thu lại 200.000 đồng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Có 1 nhu cầu, 1 lịch hiện tại (`v2`), 2 phiên bản, 1 lần đổi hoàn tất, 0 lượt thực tế, 0 giữ tạm còn hiệu lực; đã thu 300.000 đồng, còn phải thu 0, thu thêm 0, hoàn 0. Quầy dùng `LH-101/v2` lúc 10:00–10:30; `v1` vẫn giữ để giải thích giờ cũ nhưng không được tiếp nhận nữa vì đã bị thay thế và bộ phân bổ cũ đã nhả. Hai phiên bản không sinh hai nhu cầu hoặc hai khoản tiền.

**Bài 2.** `DG-102` không đủ điều kiện đổi, phải thu hồi phòng và thiết bị đã giữ; không có phân bổ mới cam kết. `DG-103` cũng không được xác nhận sau 15:07:00 vì giữ mới chưa cam kết đã hết hạn; kết thúc giữ mới theo đúng trạng thái và kiểm tra giải phóng đủ tài nguyên. `v1` vẫn hiệu lực ở 09:00–09:30 trong cả hai lần; số lần đổi hoàn tất = 0, không có thu/hoàn. Muốn thử tiếp phải kiểm tra và giữ phương án còn khả dụng, không tái sử dụng giữ chỗ đã hết hạn.

- Given cần đủ 1 phòng + 1 nhân sự + 1 thiết bị mà nhân sự không còn, When hoàn tất bước giữ của `DG-102`, Then từ chối chuyển, thu hồi phần giữ mới và không nhả cũ. Lưu nguồn lực thiếu, mã giữ phần đã có và xác nhận thu hồi.
- Given `DG-103` có hạn 15:07:00 và chưa cam kết, When xác nhận lúc 15:07:05, Then ghi hết hạn, không tạo phương án hiệu lực mới và giữ `v1`. Lưu hạn, giờ xác nhận, phiên bản kỳ vọng/thực tế và kết quả thu hồi. Cả hai tiêu chí kiểm tra nguyên nhân không thành công thay vì dùng chung một trạng thái lỗi khó giải thích.

**Bài 3.** Các số dưới đây tính bằng đồng, chỉ của `NC-103`:

| Khoản | Sau lệnh hoàn thất bại | Sau hoàn thành công |
|---|---:|---:|
| Nghĩa vụ người bệnh | 200.000 | 200.000 |
| Nghĩa vụ bên trả thay | 480.000 | 480.000 |
| Người bệnh đã nộp ban đầu | 240.000 | 240.000 |
| Đã hoàn thực tế | 0 | 40.000 |
| Còn phải hoàn người bệnh | 40.000 | 0 |
| Thực nhận ròng từ người bệnh | 240.000 | 200.000 |
| Công nợ bên trả thay chưa thu | 480.000 | 480.000 |

Ba quy tắc cần có: (1) giữ `PT-103` và liên kết điều chỉnh, chấp thuận giá, khoản hoàn với cùng nhu cầu; (2) một nghĩa vụ hoàn chỉ được chi đúng 40.000 đồng, xử lý lại theo cùng mã điều chỉnh và kiểm tra xác nhận chi để không hoàn lần hai; (3) tài chính tiếp quản lệnh lỗi, có hạn xử lý và nhật ký trạng thái. Giao dịch đổi lịch đã thành công không bị đảo để che lỗi hoàn: lỗi nằm ở nghĩa vụ thanh toán cần tiếp tục giải quyết, không chứng minh lịch mới thiếu hiệu lực.

**Bài 4.**

1. `v2` của A là lịch có hiệu lực. Yêu cầu của B dựa trên phiên bản cũ phải bị từ chối; giải phóng giữ tạm của B, không đụng phân bổ của A. B không được tự biến xác nhận cũ thành `v3`. Muốn đề nghị đổi tiếp phải đọc phương án hiện tại và thực hiện một yêu cầu có chấp thuận phù hợp, vì dữ kiện và khả dụng có thể đã thay đổi.
2. Thông báo thất bại không đảo giao dịch đã hoàn tất. Ghi nhận lỗi gửi và chuyển liên hệ lại qua kênh được phép, dùng đúng thời gian của `v2`; không gửi lại nhắc hẹn chờ của `v1` vì đó là phương án đã thay thế.
3. Có 1 nhu cầu, 1 lịch hiện tại, 2 phiên bản, 1 lần đổi thành công, 0 lượt thực tế, 200.000 đồng đã thu và 400.000 đồng còn phải thu từ bên trả thay. Sau xử lý không còn giữ tạm của B. Không có thêm lượt thực tế chỉ vì đổi lịch, cũng không có thu hoặc hoàn mới.
4. Cần mã yêu cầu A/B, phiên bản mỗi người đã đọc, thời điểm chuyển hiệu lực, xác nhận nguồn lực, trạng thái giữ tạm đã nhả, lịch sử thông báo, chứng từ `PT-021` và bảng phân bổ nghĩa vụ không thay đổi. Bộ bằng chứng giải thích cả từ chối B lẫn không thu lại 200.000 đồng, thay vì chỉ nêu “hệ thống báo lỗi”.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao biết giờ phục vụ mới nhưng không biết thời điểm ghi nhận thay đổi vẫn chưa đủ để tái hiện lịch sử?
2. Khi một nhu cầu đang có bộ phân bổ cũ và giữ tạm bộ mới, có thể kết luận tồn tại hai lịch hiện tại hoặc hai lượt phục vụ không? Vì sao?
3. Phiên bản nghiệp vụ của phương án giờ hẹn có luôn trùng với `meta.versionId` của tài nguyên trao đổi không?
4. Vì sao không tự chuyển phần bên trả thay sang người bệnh khi cam kết không còn phù hợp ở ngày mới?
5. Nếu mất phản hồi sau bước cam kết nguồn lực mới, vì sao cả việc nhả cũ lẫn tạo lại một mã yêu cầu đều có thể sai?
6. Vì sao thay đổi giờ hẹn không cho phép sửa chỉ định, nội dung kết quả hoặc gắn “không đến” cho phiên bản cũ đã được thay thế?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Giờ phục vụ là thời gian được hẹn; thời điểm ghi nhận/hiệu lực cho biết phương án nào tồn tại khi tra cứu. Thiếu chiều thời gian thứ hai sẽ không giải thích được vì sao trước giao dịch người dùng thấy giờ cũ hoặc vì sao báo cáo ngày 14/04 ghi một biến động của lịch ngày 15–16/04.
2. Không. Đó là hai bộ phân bổ có loại chiếm dụng khác nhau phục vụ cùng một nhu cầu trong giai đoạn chuyển đổi. Chỉ một phương án có hiệu lực; lượt phục vụ chỉ được ghi theo hoạt động thực tế, không theo số nguồn lực hay số giữ tạm.
3. Không mặc định trùng. Phiên bản nghiệp vụ ở bài biểu diễn phương án đổi giờ; tài nguyên có thể được cập nhật do thông tin hành chính khác. Cần quy tắc ánh xạ rõ và xác nhận khả năng lưu/đọc phiên bản của hệ thống, thay vì lấy mọi lần cập nhật kỹ thuật làm một lần đổi giờ thành công.
4. Vì thay đổi người chịu tiền là thay đổi nghĩa vụ, không phải hệ quả tự động của đổi giờ. Cần kiểm tra lại căn cứ, người có quyền chốt và sự chấp thuận phương án thay thế; nếu chưa đủ điều kiện thì chưa chuyển theo luồng bình thường, không tự áp nợ cho người bệnh.
5. Chưa có phản hồi không chứng minh giao dịch thất bại. Nhả cũ có thể làm mất bảo đảm khi chưa chuyển xong; tạo mã mới có thể thực hiện trùng một giao dịch đã thành công. Phải tra mã cũ, xác nhận trạng thái cam kết và phiên bản rồi hoàn tất hoặc xử lý bù có người chịu trách nhiệm.
6. Chỉ định và kết quả có vòng đời, nguồn gốc và thẩm quyền riêng; lịch hẹn không được sửa xóa hoạt động đã xảy ra. Phiên bản cũ đã thay thế không còn là cam kết cần đến nên gắn “không đến” sẽ làm sai chất lượng phục vụ và báo cáo; tiếp nhận phải dựa trên phương án hiệu lực.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu được một mã nhu cầu gốc xuyên suốt lịch cũ/mới, và chỉ một phương án được phép dùng ở quầy.
- [ ] Tra lại được giờ cũ, giờ mới, múi giờ, thời điểm hiệu lực, người thực hiện, lý do, chấp thuận và căn cứ chính sách của mỗi lần đổi.
- [ ] Kiểm thử đủ số đơn vị từng nguồn lực trong toàn bộ khoảng chiếm dụng; không nhả cũ chỉ vì tìm thấy ô giờ trống.
- [ ] Kiểm thử giữ mới hết hạn, thiếu một nguồn lực và tranh chấp phiên bản; không nhánh nào làm mất lịch hợp lệ hoặc xác nhận vượt chỗ.
- [ ] Gửi lặp cùng mã yêu cầu không tạo thêm phiên bản, phân bổ hay thu/hoàn; mất phản hồi có đường tra cứu, người đối soát và cách xử lý bù.
- [ ] Kiểm tra lượt đã tiếp nhận, chỉ định, dịch vụ đã thực hiện và kết quả không bị sửa xóa để phục vụ việc đổi lịch.
- [ ] Đối soát giá mới và phần từng bên chịu; tách tiền thực nhận, công nợ, khoản phải hoàn và xác nhận chi hoàn thực tế, không thu lại do đổi phiên bản.
- [ ] Vô hiệu nhắc hẹn cũ còn chờ, gửi phiên bản mới đúng người được phép; lỗi gửi có người tiếp quản và không tự đảo lịch.
- [ ] Chạy báo cáo mẫu tách nhu cầu, phiên bản, giữ tạm, lần đổi và lượt thực tế; không tính phiên bản cũ đã thay thế là không đến.
- [ ] Thử quyền đặt lịch, duyệt ngoại lệ, tài chính và kiểm tra; nhật ký/tin nhắn không lộ nội dung kết quả hay dữ liệu người bệnh không cần thiết.

## Ghi nhớ

Giá trị của luồng đổi giờ không nằm ở việc sửa được một ô ngày giờ. Nó nằm ở việc giữ được cam kết phục vụ, không mất dấu lịch sử và giải thích nhất quán cùng một giao dịch ở quầy tiếp nhận, điều phối nguồn lực, tài chính và báo cáo.

## Tài liệu tham khảo

1. [HL7 FHIR R4 — Appointment, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/appointment.html). Tra mô hình đặt hẹn, tham gia/xác nhận và phân biệt Appointment với Encounter; một ô còn trống không tự bảo đảm đặt hẹn thành công.
2. [HL7 FHIR R4 — Slot, Scope and Usage; Resource Content](https://hl7.org/fhir/R4/slot.html). Tra khoảng thời gian và trạng thái chiếm dụng; số chỗ được cấp phải theo năng lực và quy tắc được thống nhất, không chỉ đếm số dòng Slot.
3. [HL7 FHIR R4 — RESTful API, vread; Managing Resource Contention; history](https://hl7.org/fhir/R4/http.html). Tra đọc phiên bản, tra lịch sử và cập nhật kiểm tra phiên bản; khi triển khai cần xác nhận hệ thống có hỗ trợ các cơ chế này, không coi lịch sử tài nguyên là đầy đủ mọi yêu cầu bị từ chối.

Các nguồn trên dùng bản R4 cố định để đối chiếu khái niệm và trao đổi dữ liệu. Hạn giữ chỗ, phí đổi, quy tắc thu/hoàn và phân quyền trong bài là chính sách giả lập phải được cơ sở xác nhận riêng, không phải kết luận pháp lý hay hướng dẫn chẩn đoán/điều trị.
