# Chuyển giữ chỗ giữa kho khi nguồn hàng được thay đổi

> **Trọng tâm bài học:** Chuyển đúng phần quyền giữ sang nguồn đủ điều kiện, đồng thời thu hồi quyền thực hiện cũ và đối chiếu lượng khóa ở từng kho. **Nguyên tắc cốt lõi:** Một phần nhu cầu chỉ có một phương án thực hiện có hiệu lực; đổi quyền nguồn không tự di chuyển hàng vật lý hoặc tính lại tiền đã chốt.

## Mục tiêu học tập

- Phân biệt chuyển quyền giữ, điều chuyển vật lý và chuyển công việc bằng đối tượng cùng bằng chứng hoàn thành.
- Thiết kế phạm vi và bản nền của một lần chuyển theo dòng, phần số lượng và đời quyền nguồn–đích.
- Tính tồn tự do từng kho trước, trong và sau chuyển mà không cộng quyền cha/con hoặc giải phóng lặp.
- Đặc tả quyết định khi chuyển cạnh tranh với hủy, xuất, hết hạn hoặc một lần chuyển khác.
- Kiểm chứng giá đã chốt, lịch sử nguồn giao và tiền hoàn khi hàng được nhận trả tại kho khác.

## 1. Đổi nguồn hàng là đổi quyền phục vụ, không phải chuyển một con số

Một đơn đã giữ ba chiếc áo tại kho A nhưng kho B có thể giao sớm hơn. Nhân viên chọn “đổi kho” trên màn hình. Thao tác này chỉ thành công về nghiệp vụ khi phần nhu cầu cần đổi đã được kho B bảo đảm, kho A không còn được thực hiện chính phần đó, và lượng hàng được giải phóng ở A không bị cộng lại nhiều lần.

Nếu chỉ sửa `warehouse_id = B`, hệ thống có thể hiển thị đúng nguồn mới trong khi kho A vẫn đang soạn hàng theo công việc cũ. Nếu giải phóng A trước rồi mới xin giữ B, một khách khác có thể lấy hàng A trong khi B từ chối, khiến đơn đã nhận không còn nguồn phục vụ. Nếu giữ được B nhưng phản hồi bị mất, nhân viên bấm lại có thể tạo quyền giữ thứ hai tại B.

Vì vậy, đối tượng phân tích không phải là nút đổi kho mà là **một quyết định thay thế nguồn cho một phần nhu cầu cụ thể, đi kèm bằng chứng quyền giữ và khả năng thực hiện**. Thiết kế phải trả lời được năm câu hỏi:

- Đổi phần nào của đơn, từ quyền giữ nào và phiên bản nào?
- Nguồn đích đã bảo đảm được đúng mã hàng, số lượng, chất lượng và thời hạn chưa?
- Từ thời điểm nào kho cũ hết quyền soạn hoặc xuất phần hàng được chuyển?
- Nếu một bước chưa rõ kết quả, hàng ở hai nơi được khóa và đối chiếu như thế nào?
- Đơn, ưu đãi, phí và số tiền khách đã xác nhận có bị thay đổi hay không?

Bài này dùng các tình huống giả định của cửa hàng, không coi một mô hình vận hành của nhà cung cấp là chính sách chung. Phạm vi là phân tích quy tắc, dữ liệu và tiêu chí nghiệm thu cho hàng thương mại điện tử đã có nhu cầu giữ chỗ; không bàn cách xây dựng một hệ thống kho tổng quát.

## 2. Phân biệt chuyển giữ chỗ với điều chuyển hàng và chuyển công việc

Ba hành động có thể xuất hiện cùng một yêu cầu nhưng không thay thế nhau.

| Hành động | Điều thực sự thay đổi | Điều không tự thay đổi | Bằng chứng hoàn thành |
| :--- | :--- | :--- | :--- |
| Chuyển giữ chỗ A sang B | Nguồn có quyền phục vụ một phần nhu cầu của dòng đơn | Vị trí vật lý của hàng đang nằm ở A hoặc B | Quyền nguồn mới có hiệu lực, nguồn cũ hết quyền thực hiện phần đã chuyển và lượng khóa được đối chiếu |
| Điều chuyển vật lý A sang B | Hàng rời A, đi trên đường rồi được B nhận và phân loại | Quyền giữ của đơn chưa chắc đã được chuyển | Chứng từ xuất điều chuyển, số đang đi, chứng từ nhận và chất lượng |
| Chuyển công việc đóng gói/giao | Đơn vị hoặc nhân viên chịu trách nhiệm xử lý | Nguồn tồn và quyền giữ có thể vẫn giữ nguyên | Công việc mới được giao, công việc cũ bị thu hồi hoặc kết thúc đúng phạm vi |

Ví dụ, B đã có sẵn hai áo cùng mã và đủ điều kiện. Chuyển quyền phục vụ hai áo từ A sang B không làm tồn vật lý A giảm hai hoặc tồn vật lý B tăng hai. Hai kho chỉ thay đổi phần hàng đang bị giữ cho đơn. Hàng vật lý chỉ giảm khi có chứng từ xuất tương ứng.

Ngược lại, A gửi hai áo sang B nhưng hàng còn trên đường thì không được đánh dấu B đã có hai áo sẵn bán. Nếu chính sách cho nhận chờ từ nguồn điều chuyển, phải quản lý quyền trên nguồn tương lai cùng lịch hứa riêng. Không dùng nhãn “đang chuyển giữ” để che việc kho đích chưa có hàng khả dụng.

Cũng cần phân biệt:

- **Đề nghị đổi nguồn:** người dùng muốn đổi, chưa có bảo đảm mới.
- **Bảo vệ tạm tại đích:** B tạm khóa hàng trong lúc xử lý, chưa được phép giao cùng lúc với A.
- **Phân bổ có hiệu lực:** phương án hiện tại cho phép nguồn nào thực hiện phần nhu cầu nào.
- **Giải phóng đã xác nhận:** quyền cũ không còn khóa hàng hoặc quyền thực hiện, có bằng chứng kết quả.
- **Đổi nguồn xong nhưng còn nghĩa vụ tài chính:** có thể đã đổi được kho nhưng vẫn phải xử lý phí được duyệt, khoản hoàn hoặc thông báo còn thiếu.

Một nhãn duy nhất “chuyển kho thành công” không đủ diễn đạt tất cả các sự thật này.

## 3. Chọn đúng phần nhu cầu và quyền được chuyển

### 3.1. Không dùng mã sản phẩm thay cho dòng đơn

Một đơn có hai dòng cùng mã áo nhưng giá chốt hoặc điều kiện ưu đãi khác nhau. Quyền giữ cần trỏ về dòng và phần số lượng của dòng, không chỉ trỏ về mã áo. Nếu dòng L1 có ba áo, hệ thống có thể chuyển hai áo sang B và giữ một áo ở A mà không tạo dòng thương mại mới.

Một mô tả đủ rõ có thể là:

```text
Yêu cầu chuyển: MV-701
Đơn: O-2207
Dòng nhu cầu: L1, SKU AO-X-M
Phần được chuyển: phần số lượng U2 và U3 của L1
Nguồn cũ: quyền H-A-701, kho A, phiên bản 4
Nguồn mới đề nghị: kho B, cùng SKU và điều kiện chất lượng
Số lượng: 2 chiếc
Lý do: thay nguồn thực hiện theo phương án giao đã được phép
```

U2/U3 ở đây là định danh phần quyền số lượng dùng để phân bổ và đối chiếu; không mặc nhiên là số sê-ri gắn trên hai chiếc áo vật lý. Với hàng đồng nhất, cửa hàng có thể quản lý một phần số lượng bằng mã đoạn thay vì gán từng đơn vị, miễn là không dùng cùng quyền nhu cầu hai lần.

### 3.2. Tách phần còn chuyển được khỏi phần đã thực hiện

Giả sử L1 có năm áo: hai đã xuất ở A, một đang soạn có thể dừng được, hai chưa soạn. Số lượng đề nghị chuyển bốn không hợp lệ chỉ vì dòng còn năm. Cần xác định phần chưa xuất, khả năng thu hồi công việc đang soạn, và kết quả thu hồi thực tế trước khi đưa vào phạm vi.

| Tình trạng phần hàng tại nguồn | Cách xử lý yêu cầu đổi nguồn |
| :--- | :--- |
| Chỉ mới có quyền giữ, chưa có công việc thực hiện | Có thể xét chuyển theo chính sách và quyền thao tác |
| Đã gán công việc nhưng chưa lấy hàng | Phải xác minh thu hồi/khóa công việc cũ, không chỉ sửa dữ liệu đầu đơn |
| Đã lấy hàng hoặc đóng gói, còn trong kho | Chỉ chuyển khi có quy trình dừng, tháo phân bổ, xử lý nhãn và đưa hàng về tình trạng phù hợp; có thể bị từ chối |
| Đã xuất hoặc bàn giao không thể dừng | Không coi là chuyển giữ chỗ thông thường; xử lý ngoại lệ, thu hồi hoặc hậu mãi phù hợp |
| Đã hủy hợp lệ | Không chuyển một nhu cầu không còn hiệu lực; nếu khách mua lại phải có quyết định mua mới |
| Đã nhận trả | Hàng trả theo luồng nhập và kiểm tra riêng, không làm quyền giữ cũ sống lại |

Mỗi yêu cầu cần nêu rõ có cho chuyển một phần hay phải đủ toàn bộ phạm vi. “Chuyển hai chiếc nếu được một chiếc thì cũng làm” và “chỉ chuyển nếu đủ hai chiếc” là hai hợp đồng khác nhau. Không tự chọn thay khách hoặc vận hành.

### 3.3. Quan hệ giữ cấp cha và phân bổ cấp con

Nếu một quyền giữ R của L1 có ba chiếc và được phân bổ A:1, B:2, không được cộng R=3 với hai phân bổ con thành sáu chiếc đang giữ. Quyền cấp cha mô tả tổng bảo đảm; các con giải thích nguồn cụ thể của cùng bảo đảm đó.

Chuyển một phần từ A sang B phải thay đổi đúng quan hệ cha–con. Không vừa giữ nguyên con A:3 vừa thêm con B:2 rồi báo dòng đã được bảo đảm năm trong khi nhu cầu chỉ có ba. Trường hợp tạm khóa thêm nguồn trong quá trình chuyển phải được nhận diện là **khóa bảo vệ chuyển nguồn**, không được cộng thành số lượng khách đã mua hoặc lượng được phép giao.

## 4. Kiểm tra nguồn đích và tác động tới lời hứa với khách

Nguồn đích đủ số lượng tổng chưa chắc đủ điều kiện cho chính đơn này. Trước khi xin quyền mới, cần quyết định những điều kiện nào là bắt buộc và điều kiện nào chỉ dùng để xếp hạng lựa chọn.

| Nhóm điều kiện | Câu hỏi cần đặc tả | Sai lệch nếu bỏ qua |
| :--- | :--- | :--- |
| Danh tính và đơn vị | Đúng SKU, biến thể, đơn vị bán và quy đổi không? | Chuyển sang hàng khác hoặc giữ thiếu theo quy cách |
| Chất lượng, lô, hạn | Hàng có được phép bán, đáp ứng hạn còn lại và giới hạn lô không? | Có hàng trên sổ nhưng không được xuất cho khách |
| Chủ sở hữu, kênh và phạm vi | B có quyền phục vụ kênh, người bán và địa chỉ này không? | Dùng nhầm hàng dành cho kênh hoặc chủ hàng khác |
| Lượng tự do | Đã trừ đúng các quyền giữ, dự phòng và khóa khác chưa? | Bảo đảm cùng một lượng cho nhiều đơn |
| Khả năng giao | Tuyến, phương thức, giới hạn kiện và thời điểm xử lý có phù hợp không? | Đổi được kho nhưng mất cam kết giao |
| Ràng buộc giao chung | Dòng phải đi cùng quà, combo, chứng từ hoặc dòng khác không? | Tách kho làm một phần cam kết không thể thực hiện |
| Hiệu lực bằng chứng | Quyền đích có mã, số lượng và thời hạn dùng được khi chốt không? | Chốt dựa trên ảnh chụp tồn hoặc quyền đã hết hạn |

Sau khi nguồn khả thi, mới so sánh chi phí hay khoảng cách. “Kho gần nhất” là tiêu chí ưu tiên, không phải bằng chứng được phép bán.

Đổi nguồn không mặc nhiên cho phép:

- Tính lại giá theo bảng giá mới của kho B.
- Đánh giá lại ưu đãi đã chốt hoặc dùng thêm một lượt mã.
- Nhân phí khách phải trả theo số kiện mới.
- Đổi ngày hứa giao, đơn vị vận chuyển hoặc địa chỉ mà không theo chính sách thông báo/chấp thuận.
- Chuyển người được nhận tiền hoàn sang người quản lý kho mới.

Trong ca đổi kho thuần vận hành không làm thay đổi quyền lợi đã hứa, cửa hàng có thể cho phép nội bộ tự quyết. Nếu đổi kho buộc giao chậm hoặc thu thêm phí, cần bước đề xuất phương án và sự chấp thuận theo chính sách. Trạng thái “khách đồng ý giao chậm” không chứng minh B đã giữ được hàng, và B giữ được hàng không chứng minh khách đã đồng ý phí mới.

## 5. Hợp đồng nghiệp vụ và dữ liệu tối thiểu của lần chuyển

Không cần bắt đầu bằng tên bảng dữ liệu. Hãy xác định những câu hỏi phải trả lời khi xảy ra sự cố rồi mới chốt cấu trúc.

| Nhóm dữ liệu | Nội dung cần giữ | Mục đích kiểm chứng |
| :--- | :--- | :--- |
| Danh tính lần chuyển | Mã chuyển ổn định, đơn, người yêu cầu, lý do, thời điểm | Phân biệt gửi lại với một quyết định đổi nguồn mới |
| Phạm vi bất biến | Dòng, phần số lượng, SKU, đơn vị, lượng; tập phần phải đi cùng | Không đổi ngầm nội dung của cùng mã chuyển |
| Bản nền | Mã và phiên bản quyền nguồn, phương án phân bổ đang có hiệu lực | Phát hiện thao tác dựa trên nguồn cũ |
| Đích đề nghị | Kho, tập nguồn/lô được phép, phương thức và điều kiện giao | Xác minh nguồn mới đáp ứng đúng yêu cầu |
| Bảo vệ tại đích | Mã khóa/quyền đích, lượng, trạng thái, thời hạn và bằng chứng | Không chốt từ số tồn hiển thị đơn thuần |
| Điều kiện thu hồi nguồn | Công việc/nhãn cần dừng, kết quả thu hồi, người chịu trách nhiệm | Ngăn kho cũ tiếp tục xuất phần đã chuyển |
| Quyết định có hiệu lực | Được duyệt hay từ chối, phiên bản mới, phạm vi thật sự đổi | Chỉ ra nguồn hiện được phép thực hiện |
| Giải phóng và bù | Mã tác động nguồn/đích, lượng đã xác nhận, phần còn chờ, lần thử | Không cộng trả tồn hoặc tạo khóa bù nhiều lần |
| Quyền lợi và tiền | Cam kết giá/phí, chấp thuận thay đổi nếu có, tham chiếu nghĩa vụ riêng | Không biến thao tác kho thành điều chỉnh tiền ngầm |
| Lịch sử | Quan hệ yêu cầu–quyết định–tác động, kết quả và ngoại lệ | Giải thích khác biệt giữa kế hoạch và thực tế |

Mã chuyển MV-701 có thể đi qua nhiều lần truyền nhưng chỉ biểu diễn một ý định với một phạm vi đã gắn. Nếu cùng MV-701 được gửi lại với kho đích C thay vì B, hệ thống phải trả kết quả xung đột hoặc hướng dẫn lập yêu cầu mới. Không sửa nội dung của quyết định cũ cho giống dữ kiện mới.

Một lần thử gửi lệnh có thể thất bại trong khi nghiệp vụ đã thành công. Vì thế nên lưu tách kết quả tiếp nhận, quyết định nguồn có hiệu lực, và kết quả từng tác động. Không dùng thời điểm hết chờ của màn hình làm bằng chứng kho B chưa khóa hàng.

## 6. Luồng tham chiếu: bảo vệ đích, chốt thay thế, giải phóng nguồn

Không bắt buộc mọi cửa hàng có cùng cách tổ chức hệ thống. Tuy nhiên, kết quả nghiệp vụ cần bảo toàn qua các bước sau.

### 6.1. Nhận và kiểm tra bản nền

Kiểm tra quyền người yêu cầu, chủ thể đơn, phần nhu cầu còn hiệu lực, nguồn đang phục vụ và phiên bản. Nếu đơn đã chuyển A sang C bởi quyết định khác, yêu cầu cũ A sang B phải bị phát hiện lỗi thời. Không giải phóng C chỉ vì một thông báo cũ mang mã nguồn A.

Cùng lúc, xác định phần công việc ở A có thể thu hồi hay cần chờ xử lý. Nếu không thể bảo đảm kho A sẽ ngừng thực hiện phần chuyển, không công bố B được phép xuất cùng phần đó.

### 6.2. Bảo vệ lượng tại đích

B cần khóa được đủ lượng trong đúng điều kiện. Khóa này có danh tính, thời hạn và quan hệ với MV-701. Trong lúc chưa chốt, đó là hàng được bảo vệ cho việc chuyển, không phải một đơn mua mới.

Nếu B không đủ và chính sách yêu cầu chuyển đủ hai chiếc, không chốt chuyển một chiếc. Giải phóng phần bảo vệ đã lấy được theo đúng bằng chứng; giữ nguyên phương án A nếu quyền A vẫn hợp lệ và chưa thay đổi. Nếu kết quả xin khóa B chưa rõ, treo xử lý, tra đúng mã thay vì tạo yêu cầu mới.

### 6.3. Chốt một phương án có hiệu lực

Tại điểm chốt, kiểm tra lại:

1. Phần nhu cầu chưa bị hủy hoặc xuất bởi quyết định khác.
2. Bản nền nguồn A vẫn là bản được phép thay thế.
3. Bằng chứng B còn hiệu lực, đủ lượng và điều kiện.
4. Quyền thực hiện ở A đã được thu hồi/khóa đúng phạm vi theo cơ chế có thể kiểm chứng.
5. Các chấp thuận về giao/phí cần thiết đã có, nếu có thay đổi.

Khi chốt thành công, phương án mới chỉ rõ L1 còn một chiếc ở A và hai chiếc ở B. Không có hai nguồn cùng được phép xuất cho U2/U3. Sự kiện đến sau không được phục hồi quyền cũ chỉ vì nó được xử lý sau.

Nếu môi trường cho phép chốt toàn bộ tác động trong một nguồn quyết định thống nhất, quá trình có thể rất ngắn. Nếu phải phối hợp nhiều hệ thống, cần trạng thái trung gian và cơ chế bảo vệ, không giả vờ mọi nơi đã cập nhật ngay.

### 6.4. Giải phóng phần nguồn cũ và đối chiếu

Chỉ giải phóng đúng hai chiếc trong quyền A được thay thế. Không giải phóng toàn bộ quyền L1 hoặc bình thuộc L2. Xác nhận kết quả trước khi tăng lượng có thể bán lại ở A.

Có thể phương án mới đã có hiệu lực nhưng hệ thống nguồn chưa xác nhận gỡ khóa cũ. Khi đó, giữ phần khóa cũ ở trạng thái chờ giải phóng để tránh bán vượt; hiển thị rõ tình trạng này cho vận hành. Không cho A tiếp tục xuất cho đơn cũ, đồng thời không quảng cáo lượng đó là tự do khi chưa có căn cứ. Đây là tạm khóa dư có kiểm soát, không phải lý do tạo thêm đơn hoặc cộng thêm quyền giao.

### 6.5. Hoàn thành hoặc mở ngoại lệ

Hoàn thành về nguồn khi quyền đích đúng, nguồn cũ hết quyền thực hiện, các lượng khóa được đối chiếu và không còn tác động bắt buộc chưa rõ. Việc thông báo cho khách có thể có vòng đời gửi riêng. Thông báo thất bại không tự đảo một chuyển nguồn đã chốt; cần gửi lại đúng thông báo hoặc đưa vào hỗ trợ.

```mermaid
flowchart TD
    A["Tiếp nhận mã chuyển và phạm vi bất biến"] --> B{"Đúng quyền, bản nền và phần chưa xuất?"}
    B -- "Không" --> C["Từ chối hoặc trả xung đột; không đổi nguồn"]
    B -- "Có" --> D["Bảo vệ đủ lượng tại đích"]
    D --> E{"Có bằng chứng đích còn hiệu lực?"}
    E -- "Chưa rõ" --> F["Đối chiếu cùng mã; chưa cấp thêm quyền"]
    F --> E
    E -- "Không đạt" --> G["Giữ phương án cũ còn hợp lệ; gỡ bảo vệ đích đúng kết quả"]
    E -- "Đạt" --> H["Thu hồi quyền nguồn cũ và kiểm tra lại điều kiện chốt"]
    H --> I{"Phạm vi, bản nền và chấp thuận còn hợp lệ?"}
    I -- "Không" --> G
    I -- "Có" --> J["Chốt một phương án đích có hiệu lực"]
    J --> K["Giải phóng đúng phần khóa nguồn cũ"]
    K --> L{"Đã xác nhận đủ tác động bắt buộc?"}
    L -- "Chưa" --> M["Giữ khóa chờ đối chiếu; chặn nguồn cũ xuất"]
    M --> K
    L -- "Đủ" --> N["Hoàn tất nguồn; giữ lịch sử và cam kết tiền"]
```

Trước khi chốt, ưu tiên bảo toàn phương án cũ còn hợp lệ và xử lý bảo vệ đích theo kết quả thực tế. Sau khi chốt, không đảo về nguồn cũ chỉ vì phản hồi muộn; muốn đổi tiếp phải có quyết định mới hợp lệ. Sơ đồ mô tả cửa quyết định nghiệp vụ, không quy định một giao dịch kỹ thuật chung cho mọi nền tảng.

## 7. Những bất biến cần kiểm chứng ở cả đơn và từng kho

### 7.1. Bảo toàn phần nhu cầu

Với một dòng chưa xét hàng trả, có thể dùng quy ước:

```text
Lượng được chấp nhận ban đầu
  = Lượng đã hủy hợp lệ + Lượng đã xuất hợp lệ + Lượng còn phải xuất
```

Nếu một phần còn phải xuất đã có nguồn, tổng phân bổ có hiệu lực của phần đó không được vượt nhu cầu được phép thực hiện. Với mô hình bảo đảm đủ trước giao, tổng phân bổ phải đúng bằng phần đã được bảo đảm. Với mô hình có thiếu nguồn hoặc chờ hàng, phần thiếu phải được biểu diễn riêng; không dùng một quyền giữ giả để ép số bằng nhau.

Chuyển giữ chỗ không tăng lượng đặt, không giảm lượng hủy và không viết lại lượng đã xuất. Trả hàng không làm lượng đã xuất lịch sử giảm; quyền trả và nghĩa vụ hoàn có dữ liệu riêng.

### 7.2. Bảo toàn lượng có thể bán theo kho

Trong ví dụ của bài, quy ước các nhóm không chồng lấn:

- G: lượng vật lý đủ điều kiện bán tại kho, bao gồm cả phần đang bị giữ.
- B: phần dự phòng không cấp cho đơn đang xét.
- R: tổng quyền giữ cho các đơn có hiệu lực tại kho, không cộng thêm phân bổ con đã nằm trong R.
- X: khóa bảo vệ chuyển nguồn hoặc lượng chờ xác nhận giải phóng chưa được tính trong R.
- A: lượng tự do có thể cấp thêm theo chính sách của ca.

```text
A = G − B − R − X
```

Không dùng công thức này nếu nguồn dữ liệu G vốn đã là số ròng sau giữ. Mỗi đại lượng phải có phạm vi SKU–kho–đơn vị–chất lượng và mốc bằng chứng tương thích. Tồn tương lai không được trộn vào G vật lý.

Trong quá trình chuyển, X có thể làm tổng A của hai kho giảm tạm thời. Điều đó cần có hạn xử lý và chủ thể chịu trách nhiệm, nhưng không có nghĩa có thể bỏ khóa để làm báo cáo đẹp. Sau khi chuyển thuần túy và giải phóng xong, nếu không có nghiệp vụ khác, tổng lượng tự do hai kho phải trở lại như trước; vị trí của lượng tự do sẽ thay đổi.

### 7.3. Một quyền thực hiện, nhiều bằng chứng tác động

Sổ giao việc, sổ quyền giữ và sổ tồn có thể cập nhật khác thời điểm. Những điều kiện sau phải đúng về nghiệp vụ:

- Một phần nhu cầu không được đồng thời có lệnh xuất hợp lệ ở A và B.
- Một lần xác nhận giải phóng không được cộng trả hàng hai lần khi nhận thông báo lặp.
- Chuyển cha/con không làm tổng giữ tăng vì đếm hai cấp.
- Lượng đã xuất không bị giải phóng thêm như lượng chưa xuất.
- Tồn vật lý không tự đổi do chuyển quyền giữa hai kho.
- Không dùng tiền đã thu hoặc ghi chú “ưu tiên” để cấp vượt lượng khả dụng.

Các bất biến cần được kiểm tra theo dòng và phần quyền. Tổng số tiền hoặc tổng tồn toàn mạng đúng chưa đủ chứng minh không giao trùng một chiếc cụ thể về mặt quyền nhu cầu.

## 8. Ví dụ hoàn chỉnh: đổi hai áo từ A sang B rồi giao và trả một phần

### 8.1. Dữ kiện và chính sách của ca

Đơn O-2207 đã được chấp nhận, có một khoản thu thành công PAY-701:

| Dòng | Hàng | Số lượng | Đơn giá trước giảm | Giảm phân bổ đã chốt | Tiền hàng thực trả |
| :--- | :--- | ---: | ---: | ---: | ---: |
| L1 | Áo AO-X-M | 3 | 300.000 | 90.000 cho cả dòng | 810.000 |
| L2 | Bình BT-500 | 1 | 200.000 | 10.000 | 190.000 |
| Tổng hàng | | 4 | 1.100.000 tổng trước giảm | 100.000 | 1.000.000 |

Phí giao một lần cho toàn đơn là 30.000 đồng. Tổng đã thu là **1.030.000 đồng**. Mỗi áo được phân bổ giảm 30.000, nên tiền thực trả từng áo là 270.000 đồng. Cửa hàng tự chịu chi phí chia kiện do đổi nguồn, không thu thêm và không xét lại ưu đãi của đơn đã chấp nhận.

L1 ban đầu giữ ba áo tại A qua H-A-701. L2 giữ một bình tại A qua H-A-702. Chưa có phần nào xuất kho. MV-701 đề nghị chuyển U2/U3 của L1, tổng hai áo, từ A sang B; U1 của L1 và L2 giữ nguyên. Ca chỉ chấp nhận chuyển đủ hai áo, không chuyển một phần ngoài phạm vi đã duyệt.

Đối với AO-X-M, số đầu kỳ dùng đúng định nghĩa ở mục 7:

| Kho | G đủ điều kiện | B dự phòng | R của đơn khác | R của O-2207 | X | A tự do |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 10 | 1 | 2 | 3 | 0 | 4 |
| B | 8 | 1 | 1 | 0 | 0 | 6 |

B có thể giao cùng cam kết và đúng loại hàng. Nhân viên được quyền đổi nguồn trong phạm vi này. Nguồn A chưa có công việc lấy hàng không thể dừng.

### 8.2. Bảng diễn tiến của chính lần chuyển

| Mốc | Phương án có hiệu lực cho L1 | Kho A: R đơn / X / A | Kho B: R đơn / X / A | Điều được phép kết luận |
| :--- | :--- | :--- | :--- | :--- |
| T0 | A:3 | 3 / 0 / 4 | 0 / 0 / 6 | Đơn đang được A bảo đảm ba áo |
| T1: B bảo vệ hai áo cho MV-701 | A:3 | 3 / 0 / 4 | 0 / 2 / 4 | B đã bảo vệ nguồn; chưa được cho B giao cùng A |
| T2: chốt bản mới và thu hồi quyền thực hiện cũ | A:1, B:2 | 1 / 2 / 4 | 2 / 0 / 4 | B được phục vụ U2/U3; hai áo cũ ở A còn bị khóa chờ xác nhận giải phóng |
| T3: A xác nhận giải phóng đúng hai | A:1, B:2 | 1 / 0 / 6 | 2 / 0 / 4 | Chuyển nguồn hoàn thành, không còn khóa dư |

R của đơn khác giữ nguyên: A là 2, B là 1. Ở T2, X tại A là phần khóa tồn cũ chưa được xác nhận gỡ, không phải quyền cho A tiếp tục xuất U2/U3. Cơ chế giao việc phải chặn việc sử dụng bản cũ trước khi coi bản mới có hiệu lực.

Tổng A hai kho lần lượt là 10, 8, 8, 10. Không có chiếc áo vật lý nào di chuyển trong T0–T3; G của A vẫn 10, G của B vẫn 8. Trạng thái giá và PAY-701 cũng không đổi.

Nếu nhận lại thông báo “B bảo vệ thành công” của chính MV-701 sau T3, không tạo X=2 mới. Nếu nhận lại xác nhận giải phóng hai ở A, A vẫn là 6 chứ không thành 8. Hệ thống trả kết quả đã chuyển cùng phương án hiện tại và lịch sử cần thiết.

### 8.3. Hai lần giao không làm mất nguồn quyền

Kho A giao S-A gồm U1 của L1 và bình L2. Kho B giao S-B gồm U2/U3 của L1. Mỗi dòng giao trỏ về phần quyền có hiệu lực tương ứng, không chỉ trỏ đến mã hàng.

Sau khi xuất các áo, chưa có trả hàng:

| Kho | G áo sau xuất | B | R đơn khác | R của O-2207 | X | A |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 9 | 1 | 2 | 0 | 0 | 6 |
| B | 6 | 1 | 1 | 0 | 0 | 4 |

Xuất một áo tại A làm G và R của O-2207 cùng giảm một. Xuất hai áo tại B làm G và R của O-2207 cùng giảm hai. Vì hàng đó vốn đã được giữ, A tự do không tăng hoặc giảm thêm chỉ do xuất đúng quyền đã giữ.

Bình L2 có sổ riêng. Không được dùng việc L1 đổi kho để giải phóng giữ bình hoặc tạo lại lượt mã của cả đơn. Phiếu từ A dùng bản phân bổ mới, nên không thể chứa cả ba áo như kế hoạch trước chuyển.

### 8.4. Trả một áo về A không khôi phục giữ B

Khách đã nhận đủ rồi trả U2, vốn giao từ B, nhưng được cửa hàng chấp nhận nhận trả tại A. R-701 phải liên kết về L1, phần U2 và S-B. Địa điểm nhận trả là A không được đổi lịch sử giao thành S-A.

Khi A thực nhận áo trả nhưng còn chờ kiểm tra:

- Số vật lý tại A tăng một, nhưng G đủ điều kiện vẫn 9.
- Hàng chờ kiểm tra được theo dõi riêng, không nằm trong G.
- A tự do vẫn 6, không tự tăng ngay khi duyệt hoàn.
- H-A-701 và quyền B đã tiêu thụ qua xuất không được phục hồi.

Nếu kiểm tra đạt và quyết định nhập bán lại có hiệu lực, G áo A tăng lên 10 và A tự do lên 7. Nếu kiểm tra không đạt, hàng nằm ở nhóm không bán, G vẫn 9 và A tự do vẫn 6. Hai nhánh chất lượng độc lập với số tiền thực trả của áo và quyết định hoàn theo chính sách ca.

Ca chính chấp nhận hoàn đúng một áo theo phân bổ gốc, không hoàn phí giao, không tính lại mã. RF-701 thành công **270.000 đồng**:

```text
Thu ban đầu                     = 1.030.000
Hoàn một áo                     =   270.000
Thu ròng                        =   760.000

Hai áo khách giữ                = 2 × 270.000 = 540.000
Bình khách giữ                  =             190.000
Phí giao không hoàn             =              30.000
Giá trị còn giữ theo chính sách  =             760.000
```

Chuyển kho không làm giá hoàn thành 300.000, không làm mất phần giảm của U2 và không tạo thêm phí 30.000 cho S-B. Gửi lại yêu cầu hoàn cùng nghiệp vụ hoặc thông báo thành công cùng RF-701 không làm tổng hoàn tăng lên 540.000.

### 8.5. Bản bàn giao nguồn cho vận hành và kiểm thử

Một bộ hồ sơ đủ dùng cần có cả kết luận và quan hệ bằng chứng:

| Đối tượng | Kết quả cuối ca | Căn cứ cần truy được |
| :--- | :--- | :--- |
| MV-701 | Chuyển hai áo A sang B, không còn khóa dư | Yêu cầu bất biến, bản nền nguồn và bản phân bổ mới |
| L1 | Ba áo đã giao, một áo nhận trả | U1 qua S-A; U2/U3 qua S-B; U2 qua R-701 |
| Quyền A/B | Quyền cũ phần hai áo đã giải phóng; quyền giao đúng nguồn đã tiêu thụ | Mã quyền, lượng từng tác động và xác nhận nguồn |
| Tồn áo | A tự do 7 nếu hàng trả đạt; B tự do 4 | Sổ đầu kỳ, xuất, nhận trả và kết quả kiểm tra |
| Tiền | Thu 1.030.000; hoàn 270.000; ròng 760.000 | PAY-701, RF-701 và phân bổ giá từng đơn vị |
| Công việc | Không có lệnh cũ cho A xuất U2/U3 | Bằng chứng thu hồi bản cũ và phiếu nguồn mới |

Hồ sơ không chỉ nói “đổi kho thành công”. Nó phải cho phép kiểm tra ngược từ một kiện, một quyền giữ hoặc một đồng hoàn về quyết định đã tạo ra tác động đó.

### 8.6. Vì sao chọn thiết kế này và kiểm chứng nhánh biên

1. **Gắn U2/U3 với L1 và bản nền v4:** chuyển hai áo không làm L1 thành dòng mua mới; phạm vi này cũng ngăn yêu cầu cũ giải phóng U1 hoặc bình L2. Nếu một áo đã xuất, hợp đồng phải trả phạm vi không đạt chứ không tự thay nội dung MV-701.
2. **Tách X khỏi quyền giao có hiệu lực:** T1 bảo vệ B nhưng chưa cho B giao; T2 cho B giao nhưng giữ X tại A đến khi đối chiếu xong. Cách này chấp nhận giảm tự do tạm thời để không tạo hai quyền giao và không bán lại lượng khóa chưa rõ.
3. **Giữ sổ vật lý độc lập:** G không đổi ở T0–T3 vì không có hàng di chuyển. Sổ xuất mới làm G giảm; nhận trả và kiểm tra mới quyết định G có tăng lại. Không dùng đổi mã kho hay duyệt hoàn làm chứng từ nhập/xuất.
4. **Giữ phân bổ giá và nguồn giao lịch sử:** U2 vẫn giao qua S-B và thực trả 270.000 dù nhận trả tại A. Nhờ vậy truy đúng quyền đã dùng, hoàn đúng giá gốc, không nhân phí và không phục hồi giữ chỗ đã tiêu thụ.

Nhánh biên của chính ca: nếu tại T1 có bằng chứng U2 đã hủy hợp lệ trước điểm chốt, MV-701 không còn đủ phạm vi hai áo để được chốt. Không lặng lẽ chuyển riêng U3 dưới cùng yêu cầu “đủ hai”; xử lý X tại B theo kết quả thực tế và giữ phương án nguồn cho phần còn hợp lệ. Một đề nghị mới cho U3 cần bản nền mới, quyền thao tác và kiểm tra B lại. Nếu hủy phát sinh nghĩa vụ hoàn U2 thì xử lý tiền riêng, không coi gỡ X là đã hoàn 270.000.

Ba ca kiểm chứng bàn giao:

| Cho trước | Khi | Thì |
| :--- | :--- | :--- |
| MV-701 đã chốt, A còn X=2 | Nhận lại cùng yêu cầu trước khi A xác nhận gỡ | Trả quyết định cũ và trạng thái đối chiếu; không giữ B thêm hai, không cho A xuất U2/U3 |
| T3 đã xác nhận gỡ A | Nhận thêm xác nhận cùng tác động | A vẫn tự do 6, không thành 8, vì cùng một quyền chỉ được giải phóng một lần |
| U2 trả tại A nhưng kiểm tra không đạt | RF-701 hoàn thành công | G áo A vẫn 9, A tự do vẫn 6; hoàn 270.000 và thu ròng 760.000, vì chất lượng kho không thay tiền thực trả đã chốt |

## 9. Cạnh tranh, gửi lại và thông tin đến sai thứ tự

### 9.1. Chuyển nguồn cạnh tranh với hủy một phần

Cùng U2 đang được chuyển A sang B, nhân viên khác duyệt hủy U2. Cần một quyết định hiệu lực xác định phần nhu cầu còn phải thực hiện, không cho cả hai quy trình tự dựa vào bản cũ.

- Nếu hủy có hiệu lực trước điểm chốt chuyển, chuyển phải kiểm tra lại phạm vi; không chốt B cho U2 đã hủy. Phần bảo vệ đích của U2 được xử lý theo đúng kết quả.
- Nếu chuyển có hiệu lực trước, yêu cầu hủy phải làm việc trên quyền đích hiện tại B, không giải phóng A lần hai.
- Nếu quyết định hợp lệ chỉ áp dụng một phần, kết quả phải ghi rõ U2 và U3 khác nhau; không trả một nhãn tổng che thiếu nguồn.

Tiền hoàn do hủy, nếu có, dựa trên phạm vi hủy và giá chốt. Không đồng nhất “đã giải phóng tồn” với “đã hoàn tiền”.

### 9.2. Chuyển nguồn cạnh tranh với xuất tại A

Không chỉ kiểm tra trạng thái ở lúc mở màn hình. Lúc chốt phải xác minh phần đó chưa xuất và nguồn cũ đã bị thu hồi quyền thực hiện. Nếu bằng chứng xuất đã có hiệu lực trước, không chuyển phần đó như hàng chưa xuất. Nếu A thực tế xuất trái quyết định thu hồi đã có hiệu lực, ghi nhận ngoại lệ vật lý và chặn B giao thêm; không sửa lịch sử cho hai kiện trông hợp lệ.

Đây là lý do cần nguồn bằng chứng có thẩm quyền và phiên bản công việc. Một phiếu cũ được in ra không thể mặc nhiên tiếp tục có quyền sau khi phương án đã đổi.

### 9.3. Hai lần chuyển cùng phần nhu cầu

A sang B và A sang C cùng nhắm U2/U3 từ bản nền v4. Chỉ một lần được chốt trên bản nền đó. Lần còn lại phải đối chiếu lại nguồn hiện tại; không được giải phóng B vì trong lệnh của nó chỉ có A.

Nếu vận hành thật sự muốn chuyển tiếp B sang C, phải có lần chuyển mới trỏ về quyền B và bản phân bổ mới. Lịch sử A→B→C không được rút gọn thành A→C bằng cách xóa quyết định đầu, vì các khóa tạm, chi phí và công việc ở B vẫn cần giải thích.

### 9.4. Hết hạn đích và phản hồi muộn

Nếu bảo vệ B đã hết hạn trước điểm chốt, không chốt chỉ vì lệnh được gửi trong thời hạn. Nếu trạng thái tại nguồn chưa rõ, tạm ngừng quyết định và đối chiếu. Nếu B đã được chốt thành quyền thực hiện ổn định, thông báo hết hạn cũ của khóa tạm không được giải phóng quyền mới.

Cần phân biệt thời điểm nhận thông báo với hiệu lực của chính quyền được thông báo. Dùng cùng số lượng và cùng kho không đủ kết luận đó là cùng một đời quyền.

## 10. Thất bại từng phần và giới hạn của việc “hoàn tác”

| Tình huống | Trạng thái phải giữ rõ | Hướng xử lý an toàn về nghiệp vụ |
| :--- | :--- | :--- |
| B từ chối trước khi chốt, A còn hợp lệ | Phương án vẫn A; chuyển bị từ chối | Không giải phóng A; gỡ đúng phần bảo vệ B nếu đã có |
| B đã khóa nhưng phản hồi bị mất | Kết quả đích chưa rõ | Tra theo MV và mã tác động cũ; chưa cấp một khóa khác |
| Đã chốt B, A chưa xác nhận giải phóng | Phương án B; khóa cũ A chờ gỡ | Không cho A xuất; chưa tăng bán lại A; tiếp tục đối chiếu đúng tác động |
| Đã giải phóng A ngoài ý muốn, B không có quyền | Đơn thiếu nguồn hoặc kết quả chưa rõ | Không khẳng định quay về A; xin nguồn hợp lệ hoặc xử lý thiếu hàng và nghĩa vụ với khách |
| B mất chất lượng sau khi chốt | Quyền/cam kết tồn tại nhưng nguồn không còn đủ điều kiện | Chặn xuất phần ảnh hưởng; lập ngoại lệ và phương án đổi tiếp/hủy theo chính sách |
| Lệnh gỡ khóa B nhận lại sau một lần chuyển tiếp | Phải nhận diện đúng đời quyền cũ | Không tác động lên quyền mới chỉ vì cùng SKU và kho |

“Hoàn tác” không có nghĩa sửa ngược số lượng bằng dấu trừ. Trong thời gian xử lý, hàng A có thể đã được bán cho đơn khác, phần B có thể đã xuất, hoặc khách đã được chấp nhận hủy. Muốn quay lại A cần chứng minh A còn nguồn và tạo quyết định mới nếu quyết định cũ đã kết thúc. Không thu hồi quyền của người mua khác để làm lịch sử như chưa có sự cố.

Cần đặc tả trạng thái chờ xử lý và chủ thể chịu trách nhiệm, thời hạn xem xét nội bộ, điều kiện chuyển cấp hỗ trợ. Hết thời hạn kỹ thuật không tự chứng minh một tác động chưa xảy ra; cũng không xóa nghĩa vụ giao hoặc hoàn còn tồn tại.

## 11. Các biến thể làm thay đổi phạm vi chuyển

### 11.1. Chọn lại lô trong cùng kho

Chuyển từ lô L-A sang L-B trong cùng kho có thể giữ nguyên tổng R cấp kho, nhưng vẫn phải thu hồi quyền ở lô cũ và bảo vệ lô mới. Nếu cộng quyền cha cấp kho với cả hai con, hệ thống có thể báo sai thiếu hàng. Nếu bỏ quan hệ lô cũ quá sớm, người soạn có thể lấy hàng không đạt hạn dùng.

### 11.2. Combo hoặc quà tặng phụ thuộc nhau

Một dòng combo gồm một máy và hai phụ kiện có thể không được phép tách nguồn theo chính sách giao. Kiểm tra đủ từng cấu phần và tính dùng chung của nguồn. Một máy khả dụng và hai phụ kiện khả dụng không bảo đảm phương án giao chung khả thi.

Nếu quy định chỉ đổi đủ cả tập thành phần, phải chốt theo tập đó. Không chuyển máy rồi để phụ kiện ở A trong khi màn hình báo combo đã chuyển xong. Giá và phân bổ giảm của combo vẫn giữ theo thỏa thuận, không tính lại vì tách kho nội bộ.

### 11.3. Nguồn thuộc kênh khác hoặc chủ hàng khác

Kho B có hàng nhưng chỉ dành cho kênh cửa hàng hoặc chủ hàng khác. Đổi nguồn không tự trao quyền mượn hạn mức. Nếu được phép mượn, cần ghi nguồn quyền và quy tắc khi hủy/giải phóng: trả về đúng bể quyền, không mặc định về kênh đang nhận đơn.

### 11.4. Nguồn tương lai và ngày hứa

Chuyển từ hàng sẵn A sang đợt hàng sắp về B làm thay đổi bản chất bảo đảm. Cần đánh giá lại ngày có thể phục vụ và sự chấp thuận thay đổi cam kết. Chỉ giữ một lượt trong hạn mức nhận chờ không được mô tả thành đã giữ một vật thể ở B.

### 11.5. Đơn thanh toán COD hoặc đã thu tiền

Nguồn quyền hàng không đồng nhất với nguồn tiền. Với COD, chuyển kho không có khoản hoàn giả chỉ vì gỡ một quyền giữ; tiền chưa thu khác tiền đã hoàn. Với trả trước, nếu không tìm được nguồn sau sự cố, có thể phát sinh nghĩa vụ hoàn, nhưng phải có quyết định hủy/đền bù đúng phạm vi chứ không hoàn chỉ từ trạng thái lỗi chuyển kho.

## 12. Tiêu chí nghiệm thu theo kết quả có thể quan sát

Các tiêu chí cần gắn với chính sách ca đã chọn, không chỉ kiểm tra thông báo “thành công”.

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC01 | L1 giữ ba áo ở A, B đủ hai, chưa có xuất | Chuyển U2/U3 được chốt và đối chiếu xong | L1 có A:1/B:2; lượng đặt vẫn ba; G của hai kho không đổi |
| AC02 | B chỉ đủ một, quy định phải chuyển đủ hai | Xử lý yêu cầu chuyển hai | Không chốt một; A còn phương án cũ nếu vẫn hợp lệ; phần bảo vệ B được theo dõi/gỡ đúng |
| AC03 | B đã khóa hai nhưng kết quả gửi về chưa rõ | Gửi lại cùng MV và nội dung | Không khóa thêm hai; trả trạng thái hoặc kết quả của cùng lần chuyển |
| AC04 | MV đã gắn A→B, hai áo | Gửi cùng MV nhưng đích C hoặc lượng ba | Trả xung đột, không sửa quyết định cũ và không tạo tác động mới |
| AC05 | A→B đã chốt | Nhận lại xác nhận giải phóng hai áo cũ A | Tồn tự do A không tăng lần thứ hai |
| AC06 | Hai áo đã sang quyền B | Phiếu cũ A yêu cầu xuất chính hai áo | Bị chặn theo bản nguồn hiện tại; không tạo hai lần giao hợp lệ |
| AC07 | Một áo đã xuất hợp lệ tại A trước điểm chốt | Yêu cầu chuyển gồm áo đó | Không chuyển áo đã xuất như phần chưa xuất; kết quả chỉ rõ phạm vi không đạt |
| AC08 | Hủy U2 đã có hiệu lực | Điểm chốt chuyển U2/U3 kiểm tra lại bản nền | Không cấp quyền B cho U2 đã hủy; không che việc đổi phạm vi |
| AC09 | A→B và A→C cùng dùng bản nền v4 | Cả hai cạnh tranh chốt | Chỉ một quyết định hiệu lực cho phần đó; lần còn lại thấy bản nền không còn phù hợp |
| AC10 | Khóa tạm B hết hạn trước chốt | Nhận thông báo thành công của một lần gửi trước | Không chốt từ bằng chứng hết hiệu lực, không cướp nguồn đã cấp cho đơn khác |
| AC11 | Khóa tạm đã được chuyển thành quyền B mới | Thông báo hết hạn đời khóa cũ đến | Không giải phóng quyền B mới |
| AC12 | A còn khóa cũ chờ xác nhận gỡ sau khi B có hiệu lực | Màn hình tính khả dụng A | Chưa quảng cáo lượng khóa chưa rõ là tự do; công việc A vẫn bị chặn đúng phần |
| AC13 | MV chỉ đổi nguồn thực hiện, không đổi quyền lợi | Tách thành hai kiện | Giá, giảm, lượt mã và phí khách trả không tăng hoặc tính lại |
| AC14 | U2 giao từ B, nhận trả tại A | Nhận hàng trả rồi kiểm tra | Lịch sử giao vẫn B; chỉ nhánh được phép bán lại mới tăng G ở A; quyền giữ cũ không sống lại |
| AC15 | Một áo thực trả 270.000, đã thu đủ đơn | Duyệt và hoàn U2 theo chính sách ca | Hoàn 270.000 đúng một lần, không dùng giá 300.000 hay giá tại kho mới |
| AC16 | Tồn, công việc hoặc quyền nguồn mâu thuẫn | Chưa đủ căn cứ kết luận chuyển hoàn tất | Có ngoại lệ, phạm vi bị chặn và người xử lý; không tự chọn một nhãn đẹp rồi bỏ nghĩa vụ |

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa trong đặc tả |
| :--- | :--- | :--- |
| Đổi kho trên đầu dòng nhưng không đổi quyền và công việc | A vẫn soạn, B cũng xuất | Gắn phần nhu cầu, phiên bản phân bổ và thu hồi công việc cũ |
| Giải phóng A trước khi có bảo đảm B | Mất nguồn của đơn đã nhận | Định nghĩa cửa chốt và khóa bảo vệ đích trước khi bỏ bảo đảm cũ |
| Đếm khóa đích tạm thành lượng mua tăng thêm | Lượng giữ và báo cáo giao vượt nhu cầu | Phân loại khóa chuyển riêng; chỉ một phương án thực hiện có hiệu lực |
| Cộng quyền cha với các phân bổ con | Tính thiếu hàng hoặc giải phóng dư | Chọn hạt đếm không chồng lấn, giữ quan hệ bao gồm rõ |
| Trừ tồn vật lý A và cộng B ngay khi chuyển quyền | Sổ kho tạo hàng đi đường không có chứng từ | Tách chuyển quyền với điều chuyển vật lý |
| Nhận timeout rồi tạo mã chuyển mới | B khóa hàng hai lần hoặc A được trả tồn hai lần | Dùng danh tính nghiệp vụ ổn định, đối chiếu kết quả chưa rõ |
| Chấp nhận lệnh cũ mà không kiểm tra bản nền | Chuyển hoặc giải phóng nhầm nguồn vừa đổi | Yêu cầu phiên bản và nguồn quyền hiện tại tại lúc chốt |
| Dùng cùng số lượng để gán sự kiện hết hạn vào quyền mới | Giải phóng hàng B đang phục vụ đơn | Đối chiếu mã, đời quyền và quan hệ chuyển đổi |
| Cho chuyển cả lượng đã xuất | Tạo nhu cầu giao trùng hoặc mất lịch sử | Chỉ chuyển phần chưa thực hiện và có thể thu hồi đúng quy trình |
| Tính lại giảm giá hay thu thêm phí ngầm vì kho xa | Khách bị thay đổi cam kết không được duyệt | Tách phương án nguồn khỏi điều chỉnh thương mại; ghi chấp thuận nếu cần |
| Nhận trả ở A rồi khôi phục giữ cũ của B | Giữ hàng cho đơn đã thực hiện, tăng sai tồn bán | Nhập trả và kiểm tra theo chứng từ riêng; không hồi sinh quyền cũ |
| Báo hoàn tất khi nguồn cũ còn khóa hoặc vẫn được xuất | Báo cáo đẹp nhưng hàng và công việc chưa an toàn | Định nghĩa rõ hoàn tất nguồn, giải phóng, công việc và ngoại lệ chưa xong |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với O-2207. Số tiền dùng đồng; mỗi đề nêu chính sách cần thiết để tự giải, không cộng dồn kết quả giữa các bài.

### Bài 1. Chuyển hai chiếc mà không di chuyển vật lý

Với một SKU, kho M có G=12, B=2, giữ cho đơn khác=3 và giữ cho đơn Q ba chiếc. Kho N có G=9, B=1, giữ cho đơn khác=2, chưa giữ cho Q. Không có khóa khác. Q yêu cầu chuyển hai trong ba chiếc từ M sang N; chưa có xuất và nguồn N đủ điều kiện.

Hãy lập bảng cho ba mốc: trước chuyển; N bảo vệ hai nhưng chưa chốt; chuyển hoàn tất và M đã xác nhận giải phóng. Mỗi mốc nêu phần nhu cầu được phép thực hiện ở từng kho, A mỗi kho và G. Giải thích vì sao tổng A tạm giảm không có nghĩa khách đã mua thêm hai.

<details>
<summary>Tự đối chiếu bài 1</summary>

- Ban đầu M: A=12−2−3−3=4; N: A=9−1−2=6. Quyền của Q là M:3.
- Khi N bảo vệ hai: M vẫn A=4; N có X=2 nên A=4. Quyền thực hiện hiệu lực vẫn M:3; N chưa được giao phần đó.
- Khi chốt và giải phóng xong: Q là M:1/N:2. M: A=12−2−3−1=6; N: A=9−1−2−2=4.
- G của M vẫn 12 và G của N vẫn 9 cả ba mốc vì chưa có nghiệp vụ vật lý.
- Tổng A lần lượt 10, 8, 10. Hai chiếc bị khóa thêm tạm thời để bảo vệ chuyển, không phải nhu cầu tăng. Bảng phải tách X khỏi số lượng có quyền giao, không cộng thành Q=5.

</details>

### Bài 2. Chuyển cạnh tranh với xuất kho

Đơn K giữ ba máy tại A. Hai máy U1/U2 đã có quyết định xuất hợp lệ trước khi yêu cầu MV-K chuyển cả ba sang B được chốt. U3 chưa xuất và chưa lấy hàng. B có ba máy đủ điều kiện. Chính sách cho phép đề nghị lại phạm vi còn hợp lệ nhưng không tự thay nội dung của yêu cầu đã gắn.

Hãy xác định số lượng tối đa còn có thể xét chuyển thông thường; kết quả cần trả cho MV-K; điều kiện để lập yêu cầu mới; và cách xử lý nếu một phiếu A cũ tiếp tục yêu cầu U3 sau khi chuyển riêng U3 đã hoàn tất.

<details>
<summary>Tự đối chiếu bài 2</summary>

Chỉ U3, một máy, còn có thể xét chuyển thông thường. U1/U2 đã xuất nên không được “chuyển giữ” lại như hàng chưa thực hiện. MV-K đã gắn ba máy phải trả kết quả không đạt phạm vi hoặc yêu cầu điều chỉnh theo hợp đồng; không báo đã chuyển đủ ba và không tự đổi MV-K thành một máy.

Một yêu cầu mới cho U3 cần trỏ đúng quyền và phiên bản còn có hiệu lực ở A, kiểm tra B còn đủ một máy và thu hồi quyền thực hiện cũ của A. Sau chốt, phiếu cũ A cho U3 phải bị chặn hoặc thu hồi có bằng chứng. Nếu A thực tế đã xuất trái quyết định, phải ghi ngoại lệ và ngăn B giao trùng, không sửa số lượng đã xuất cho khớp nhãn.

</details>

### Bài 3. Phản hồi mất và chấp nhận gửi lại

MV-P đã chốt chuyển hai áo từ A sang B. B đang giữ đúng hai cho đơn P; A vẫn có phần khóa cũ X=2 chờ xác nhận gỡ. Người dùng không nhận được phản hồi nên gửi lại cùng MV-P, cùng nội dung. Sau đó hệ thống nhận hai bản tin xác nhận giải phóng của cùng tác động A, rồi một bản tin hết hạn của khóa tạm B đã được thay bằng quyền thực hiện B mới.

Nêu kết quả từng bước. Cần những quan hệ dữ liệu nào để không tạo hoặc giải phóng sai quyền? Có được kết luận chuyển thất bại vì A chưa trả lời ngay không?

<details>
<summary>Tự đối chiếu bài 3</summary>

Gửi lại cùng MV-P trả quyết định đã chốt và trạng thái đối chiếu đang còn, không giữ B thêm hai. Khi xác nhận gỡ A hợp lệ đầu tiên được áp dụng, X của đúng phần cũ giảm từ 2 xuống 0 và A tự do tăng hai. Bản tin lặp của cùng tác động không tăng lần hai.

Bản tin hết hạn chỉ áp dụng cho đời khóa tạm B. Quan hệ khóa tạm→quyền mới và danh tính quyền cho biết không được giải phóng hai áo đang thuộc quyền thực hiện B. Cần mã MV, phạm vi bất biến, bản nền, mã tác động, mã/đời quyền nguồn–đích và phiên bản phương án có hiệu lực.

A trả lời muộn không tự đảo quyết định. Khi chưa xác nhận gỡ, giữ phần khóa cũ theo dõi và không cho A xuất theo bản cũ. Trạng thái là đã chốt nguồn mới nhưng còn đối chiếu, không phải bằng chứng B chưa được giữ.

</details>

### Bài 4. Bàn giao một lần đổi nguồn có hậu mãi

Đơn R có hai áo, mỗi áo trước giảm 250.000; tổng giảm cho hai áo là 50.000, chia đều. Một cốc giá 150.000 không được giảm. Phí giao toàn đơn là 20.000. Khách đã trả đủ. Ban đầu giữ tất cả ở A, sau đó một áo được chuyển hợp lệ sang B và giao từ B; áo còn lại và cốc giao từ A. Đổi nguồn thuần vận hành không tính lại giá, không thu thêm phí.

Khách trả áo giao từ B tại A. Chính sách hoàn tiền thực trả của áo, không hoàn phí giao và không xét lại ưu đãi. Áo đã được nhận nhưng kiểm tra không đạt để bán lại. Khoản hoàn đang chờ và cùng yêu cầu hoàn được gửi lại hai lần.

Hãy bàn giao: nguồn lịch sử của từng phần; tiền phải hoàn và thu ròng khi hoàn thành; tác động tới tồn bán tại A; trạng thái tiền trong lúc đang chờ; bốn tiêu chí Given–When–Then bao phủ chuyển nguồn, giá, hàng trả và hoàn lặp.

<details>
<summary>Tự đối chiếu bài 4</summary>

- Áo thứ nhất giữ nguồn giao A; áo thứ hai giữ nguồn giao B sau quyết định chuyển; cốc nguồn A. Nơi nhận trả A không viết lại nguồn giao áo thứ hai thành A.
- Tiền thực trả mỗi áo: 250.000−25.000=225.000. Tổng đã thu: 450.000+150.000+20.000=620.000. Nghĩa vụ hoàn một áo là 225.000. Khi hoàn thành công, thu ròng=395.000, bằng áo giữ 225.000+cốc 150.000+phí 20.000.
- Hàng trả thực nhận làm tăng vật lý ở A nhưng không tăng G đủ điều kiện bán khi kiểm tra không đạt. Không phục hồi quyền giữ cũ tại B hay A.
- Khi hoàn chờ, tiền đã hoàn thực tế chưa tăng theo khoản này; nghĩa vụ 225.000 và phần hạn mức đang xử lý phải được thể hiện. Gửi lại cùng nghiệp vụ không tạo ba khoản hoàn.
- **Cho trước** một áo đã chuyển và nguồn cũ hết quyền, **khi** A dùng phiếu cũ để xuất phần đó, **thì** thao tác bị chặn theo bản phân bổ hiện hành, vì không được có hai nguồn giao cùng phần nhu cầu.
- **Cho trước** chuyển nguồn thuần vận hành, **khi** hệ thống chia thành hai kiện, **thì** tổng đã chốt vẫn 620.000 và giảm từng áo vẫn 25.000, vì nguồn thực hiện không thay hợp đồng giá.
- **Cho trước** áo giao từ B được nhận trả tại A nhưng kiểm tra không đạt, **khi** cập nhật kết quả kho, **thì** tăng hàng không bán ở A, không tăng khả dụng và vẫn truy lịch sử về B.
- **Cho trước** khoản hoàn 225.000 đang xử lý, **khi** cùng yêu cầu được gửi lại hai lần hoặc thông báo thành công được gửi lặp, **thì** chỉ một nghĩa vụ và một tác động hoàn thành công được tính, thu ròng cuối vẫn 395.000.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đổi nguồn từ A sang B không phải bằng chứng giảm tồn vật lý A và tăng tồn vật lý B?
2. B đã bảo vệ đủ hai áo nhưng A vẫn có quyền xuất theo bản cũ: có thể công bố chuyển hoàn tất chưa? Vì sao?
3. Vì sao tổng tồn tự do hai kho có thể giảm tạm thời dù khách không mua thêm?
4. Cùng mã chuyển nhưng người gửi đổi kho đích có phải gửi lại an toàn không? Điều gì phải được bảo toàn?
5. Vì sao thông báo hết hạn của khóa tạm không được áp dụng cho quyền đích mới chỉ vì cùng SKU và số lượng?
6. Một áo giao từ B được nhận trả tại A: nguồn lịch sử, quyền giữ và tiền hoàn có quan hệ gì với nơi nhận trả?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Chuyển nguồn thay quyền phục vụ phần nhu cầu; hàng vẫn nằm tại từng kho cho đến khi có chứng từ vật lý. G chỉ thay theo xuất, nhận hoặc phân loại có căn cứ, nên đổi quyền thuần túy không được giả lập điều chuyển hàng.
2. Chưa. Bảo vệ đích chưa đủ để loại trừ giao trùng. Phải thu hồi hoặc khóa đúng quyền thực hiện cũ, kiểm tra điều kiện tại điểm chốt và đối chiếu phần giải phóng bắt buộc; nguồn nào chưa được phép xuất cần được biểu diễn rõ.
3. Nguồn cũ có thể còn khóa trong khi đích đã được bảo vệ. X giải thích phần khóa chuyển tạm này, không phải nhu cầu mua mới; chỉ giải phóng sau bằng chứng đúng, không bỏ khóa để làm số tự do đẹp.
4. Không. Mã chuyển đã gắn phạm vi bất biến gồm nguồn, đích, dòng/phần lượng và bản nền. Đổi đích là xung đột hoặc ý định mới cần quyết định mới, không sửa lịch sử của yêu cầu cũ và không tự tạo tác động tiếp.
5. Hai bản ghi thuộc hai đời quyền khác nhau. Quan hệ khóa tạm→quyền thực hiện cùng mã tác động và phiên bản giúp nhận ra thông báo cũ chỉ kết thúc đời khóa cũ; áp dụng theo SKU/lượng sẽ giải phóng nhầm hàng đang phục vụ đơn.
6. Nơi nhận trả quyết định nơi ghi nhận hàng vật lý và kiểm tra, không viết lại nơi đã giao. Quyền giữ cũ đã tiêu thụ không sống lại; tiền hoàn theo phần hàng, giá/phân bổ và chính sách đã chốt, không theo kho nhận hay giá hiện hành.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lần chuyển chỉ rõ đơn, dòng, phần số lượng, quyền nguồn và phiên bản nền; không dùng SKU đơn thuần thay cho phạm vi.
- [ ] Xác định phần đã xuất, đã hủy hoặc công việc không thể thu hồi để loại khỏi chuyển giữ thông thường.
- [ ] Kiểm tra nguồn đích đúng SKU, đơn vị, chất lượng, kênh/chủ hàng, lịch giao và hạn dùng của bằng chứng.
- [ ] Chỉ chốt khi đích được bảo đảm và nguồn cũ không còn quyền thực hiện cùng phần; có kết quả rõ khi cạnh tranh.
- [ ] Tách quyền giao có hiệu lực khỏi khóa bảo vệ X, không cộng quyền cha và phân bổ con.
- [ ] Chứng minh G không đổi trong chuyển quyền thuần túy; chứng từ vật lý và nhập trả được theo dõi riêng.
- [ ] Chỉ tăng tồn tự do nguồn cũ sau xác nhận giải phóng đúng phần, không tăng lần hai khi thông báo lặp.
- [ ] Gửi lại cùng mã/cùng nội dung trả cùng quyết định; cùng mã đổi đích, lượng hoặc bản nền có kết quả xung đột rõ.
- [ ] Khi chưa rõ kết quả, giữ trạng thái đối chiếu và chặn công việc sai nguồn; không tạo mã mới để thử lại mù.
- [ ] Thông báo hết hạn nhận diện đúng đời quyền, không xóa quyền mới đã thay khóa tạm.
- [ ] Đổi nguồn không tính lại giá, giảm, lượt mã hoặc phí đã chốt; mọi thay đổi quyền lợi cần quyết định/chấp thuận riêng.
- [ ] Hàng nhận trả khác kho giữ nguồn giao lịch sử; chất lượng quyết định tồn bán lại, còn hoàn tiền dùng quyền và phân bổ gốc.

## Ghi nhớ

Một bản đặc tả đổi nguồn tốt cho phép trả lời đồng thời ba câu: khách còn được phục vụ phần nào, kho nào hiện được phép làm việc đó, và lượng hàng nào thực sự có thể hứa cho người mua tiếp theo. Chỉ đổi một mã kho không đáp ứng được ba câu hỏi này.

## Tài liệu tham khảo

1. [Shopify Admin GraphQL — fulfillmentOrderMove](https://shopify.dev/docs/api/admin-graphql/latest/mutations/fulfillmentOrderMove): Tra phạm vi chuyển phần hàng chưa thực hiện, điều kiện nguồn đích và đối tượng kết quả; dùng đối chiếu việc đổi nguồn công việc, không đồng nhất với điều chuyển vật lý hoặc áp nguyên chính sách nền tảng cho cửa hàng.
2. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra sự khác nhau giữa hàng tại kho, có thể bán, đã cam kết, không bán và đang về; dùng kiểm tra định nghĩa G/R/X của ca, không coi các ký hiệu bài là tên trường Shopify.
3. [commercetools — Inventory overview](https://docs.commercetools.com/api/inventory-overview): Tra quan hệ SKU, Supply Channel, dòng hàng và quyền giữ để đối chiếu hạt dữ liệu nguồn. Các mô hình và thời hạn nền tảng là ví dụ tham khảo, không thay cho chính sách chuyển quyền đã đặc tả.
