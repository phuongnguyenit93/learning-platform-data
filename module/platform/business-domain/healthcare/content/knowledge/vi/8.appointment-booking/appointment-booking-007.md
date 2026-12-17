# Phát hiện hai người cùng giữ chỗ cuối của một khung giờ

> **Trọng tâm bài học:** Xác định khi nào hai yêu cầu hợp lệ thực sự tranh chấp cùng suất cuối, rồi đối chiếu quyền giữ chỗ và lịch hẹn tại cùng một ranh giới quyết định. **Nguyên tắc cốt lõi:** Mọi kênh phải bảo toàn sức chứa, chuyển giữ chỗ sang xác nhận mà không nhân đôi quyền, và trả lại kết quả của thao tác cũ mà không cấp suất lần nữa.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt ý định đặt, thao tác và lần gửi với quyền giữ chỗ, lịch hẹn, lượt khám, chỉ định và kết quả.
- Tính `B`, `H`, `R` từ các quyền có hiệu lực tại cùng thời điểm, phát hiện vượt sức chứa hoặc chồng lấn trên một suất.
- Đặc tả kết quả phân xử hai ý định hợp lệ và kết quả gửi lại cùng thao tác mà không lặp tác động.
- Kiểm chứng chuyển giữ chỗ sang xác nhận, hết hạn và giải phóng bằng bảng diễn tiến cùng tiêu chí Given–When–Then.
- Lập bộ bằng chứng đối soát và thông báo đúng quyền khi số dư chưa đáng tin, không tự hủy cam kết hoặc làm phát sinh nghĩa vụ viện phí.

## 1. Vấn đề cần phân tích

Một nhân viên tổng đài và một người dùng cổng đặt lịch cùng nhìn thấy thông báo “còn 1 suất”. Cả hai gửi yêu cầu hợp lệ cho hai người bệnh khác nhau. Nếu mỗi kênh tự coi thông tin vừa xem là quyền giữ chỗ, cơ sở có thể hứa cùng một suất cho hai người.

Đây không nhất thiết là hành vi lạm dụng. Hai bên có thể thao tác đúng, không biết đến nhau và không gửi bất kỳ yêu cầu bất thường nào. Sai lệch nằm ở cách hệ thống quyết định ai được chiếm năng lực phục vụ và cách kết quả đó được phản ánh qua các kênh.

Bài học tập trung vào ba câu hỏi nghiệp vụ:

1. Điều gì chứng minh một người thực sự đang giữ chỗ cuối, thay vì chỉ đang xem chỗ trống hoặc chờ xử lý?
2. Khi hai ý định đặt lịch độc lập đến gần như đồng thời, kết quả nào hợp lệ và kiểm chứng bằng dữ liệu nào?
3. Khi một ý định được gửi lại vì chưa nhận phản hồi, làm sao không tạo thêm giữ chỗ hoặc lịch hẹn?

Phạm vi là vận hành đặt lịch của cơ sở y tế, không hướng dẫn chẩn đoán, điều trị hay đánh giá mức ưu tiên chuyên môn. Toàn bộ mã định danh, ngày giờ, năng lực và quy tắc thời hạn dưới đây là dữ liệu giả lập để phân tích yêu cầu, không phải chính sách mặc định của mọi cơ sở.

## 2. Tách đúng những đối tượng đang được đếm

### 2.1. Hồ sơ người bệnh không phải lịch hẹn

| Đối tượng | Ý nghĩa trong bài | Có chiếm suất đặt lịch không? |
|---|---|---|
| Hồ sơ người bệnh | Danh tính hành chính được cơ sở quản lý | Không, chỉ vì hồ sơ tồn tại |
| Ý định đặt lịch | Mong muốn đặt cho một người, một nhu cầu và khung giờ xác định | Không, trước khi được cấp giữ chỗ |
| Lần gửi yêu cầu | Một lần chuyển thao tác đến bộ phận xử lý | Không tự nó tạo quyền chiếm suất |
| Giữ chỗ | Quyền tạm thời sử dụng một suất, có chủ thể và hạn hiệu lực | Có, trong khoảng hiệu lực |
| Lịch hẹn đã xác nhận | Cam kết đặt lịch được cơ sở ghi nhận | Có, theo quy tắc năng lực của khung giờ |
| Lượt khám | Đối tượng theo dõi một lần tiếp nhận/phục vụ thực tế | Không được tạo thêm chỉ vì gửi lại yêu cầu giữ chỗ |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ thuộc quy trình riêng | Không phát sinh chỉ vì có giữ chỗ |
| Kết quả dịch vụ | Đầu ra gắn với chỉ định, có quản lý phiên bản khi điều chỉnh | Không phải bằng chứng về quyền giữ suất |

Trong mô hình học tập, xử lý giữ chỗ không tạo lượt khám, chỉ định hoặc kết quả. Việc tiếp nhận sau này là một luồng khác. Nếu có gộp hai hồ sơ người bệnh trùng, lịch sử yêu cầu và phân bổ vẫn phải giữ liên kết cũ/mới để truy nguyên; gộp hồ sơ không được dùng để xóa dấu vết hai lần cấp cùng một suất.

FHIR R4 phân biệt `Appointment` với `Encounter`; một lịch hẹn có thể dẫn tới một hoặc nhiều lượt phục vụ. Tài liệu cũng lưu ý rằng thấy thời gian khả dụng chưa bảo đảm đặt được lịch. Những phân biệt này hỗ trợ cách đặt ranh giới bài toán, không cung cấp sẵn quy tắc giải quyết mọi tranh chấp suất cuối. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html).

### 2.2. Khung giờ và đơn vị năng lực

Khung giờ không chỉ là chuỗi “09:00”. Đối tượng cần kiểm soát phải xác định tối thiểu cơ sở, lịch phục vụ, ngày, thời điểm bắt đầu/kết thúc, loại dịch vụ hành chính được phép đặt và nhóm năng lực dùng chung.

Hai khung giờ cùng nhãn nhưng khác cơ sở chưa chắc cạnh tranh cùng một suất. Ngược lại, hai tên hiển thị khác nhau vẫn có thể dùng chung một nguồn năng lực. BA cần xác định đúng phạm vi đếm trước khi kết luận quá chỗ.

FHIR R4 mô tả `Slot` là khoảng thời gian có thể dùng để đặt lịch; một slot có thể được phân bổ cho nhiều lịch hẹn trong giới hạn do hệ thống quyết định. Vì vậy, không được suy ra mọi slot đều chỉ chứa một người. Bài này dùng sức chứa cụ thể và cấm vượt sức chứa theo chính sách giả lập. [HL7 FHIR R4: Slot](https://hl7.org/fhir/R4/slot.html).

## 3. Bộ dữ liệu xuyên suốt: hai yêu cầu đều hợp lệ

### 3.1. Trạng thái ban đầu

Cơ sở giả lập `CS-MINH-AN`, lịch phục vụ `SCH-HC-03`, cung cấp khung giờ `SL-007` ngày **12/04/2027, 09:00–09:15, UTC+07:00**. Đây là lịch dịch vụ giả lập; bài không bàn về nội dung chuyên môn của dịch vụ.

| Dữ kiện | Giá trị |
|---|---|
| Tổng sức chứa đang được phê duyệt của `SL-007` | 6 suất |
| Lịch hẹn đã xác nhận và còn chiếm chỗ | 5 |
| Giữ chỗ đang hiệu lực | 0 |
| Số suất còn có thể cấp | 1 |
| Cho phép vượt sức chứa | Không |
| Thời gian giữ chỗ | 120 giây kể từ quyết định cấp |
| Chính sách phân xử | Thứ tự tiếp nhận tại đầu mối quyết định chung |
| Điều kiện đặt | Hai người đều đã qua kiểm tra hành chính và có quyền đặt |
| Thu tiền ở bước giữ chỗ | Không |

Để quan sát rõ quyền sở hữu, gọi đơn vị năng lực còn lại là `SU-06`; năm suất khác đã có chủ thể và không thay đổi trong ca chính. Đây là nhãn học tập của một suất, không phải yêu cầu bắt buộc phải lưu mọi suất thành một bản ghi riêng.

### 3.2. Hai ý định độc lập

| Trường | Yêu cầu A | Yêu cầu B |
|---|---|---|
| Hồ sơ người bệnh giả lập | `NB-FA-101` | `NB-FB-202` |
| Người thao tác | Người đặt đã được xác thực | Nhân viên tổng đài `NV-TD-08` có quyền |
| Kênh | Cổng người dùng | Tổng đài |
| Mã ý định | `INT-A007` | `INT-B007` |
| Mã thao tác giữ chỗ | `OP-A-HOLD-01` | `OP-B-HOLD-01` |
| Khung giờ yêu cầu | `SL-007` | `SL-007` |
| Số suất cần | 1 | 1 |
| Tính hợp lệ hành chính | Đạt | Đạt |

Hai yêu cầu hợp lệ không có nghĩa cả hai đều phải được cấp. Tính hợp lệ hành chính là điều kiện để được xét, còn khả năng cấp phụ thuộc năng lực tại thời điểm ra quyết định.

Hai kênh cùng hiển thị “còn 1 suất” lúc 07:59:58 không phải bằng chứng cả hai đã có quyền giữ. Khi tiếp nhận hai yêu cầu gần như đồng thời, đầu mối chung ghi A ở thứ tự `Q-610`, B ở `Q-611`. Đây là thứ tự của hệ thống điều phối đã thống nhất, không phải đồng hồ trên hai thiết bị và không phụ thuộc tốc độ gửi thông báo.

Nếu chính sách thực tế dùng hàng chờ hoặc tiêu chí ưu tiên khác, phải mô tả lại chính sách đó và cơ chế phân xử trường hợp ngang nhau. Không tự suy diễn ưu tiên chuyên môn từ thông tin hồ sơ trong bài toán hành chính này.

## 4. Bất biến nghiệp vụ để phát hiện cấp trùng

### 4.1. Bất biến sức chứa

Gọi tại thời điểm quyết định `t`:

- `C(t)`: sức chứa được phê duyệt đang có hiệu lực của đúng nhóm năng lực.
- `B(t)`: số suất đã xác nhận và vẫn đang chiếm năng lực của khung giờ.
- `H(t)`: số suất giữ chỗ đang hiệu lực, chưa chuyển thành suất đã xác nhận.
- `R(t)`: số suất còn có thể cấp.

```text
R(t) = C(t) - B(t) - H(t)
B(t) + H(t) <= C(t)
R(t) >= 0
```

`H` và `B` phải là hai nhóm không giao nhau. Khi xác nhận một giữ chỗ một suất, chuyển `H - 1` và `B + 1` trong cùng quyết định nghiệp vụ. Nếu đếm giữ chỗ cũ và lịch hẹn mới đồng thời như hai quyền độc lập, hệ thống có thể báo đầy giả; nếu xóa giữ chỗ trước rồi mới tạo lịch hẹn mà tạm coi suất đã rảnh, có thể cấp trùng.

Ca ban đầu: `C = 6`, `B = 5`, `H = 0`, nên `R = 1`. Sau khi cấp giữ chỗ cho A: `B = 5`, `H = 1`, `R = 0`. Nếu tiếp tục cấp một giữ chỗ độc lập cho B mà không có giải phóng trước đó: `5 + 2 = 7 > 6`. Đây là vi phạm, dù cả hai hồ sơ và mọi trường dữ liệu đầu vào đều hợp lệ.

### 4.2. Bất biến quyền sở hữu một suất

Với `SU-06`, tại cùng một thời điểm chỉ tồn tại tối đa một quyền chiếm suất có hiệu lực. Chủ thể có thể là giữ chỗ hoặc lịch hẹn, không đồng thời là hai chủ thể độc lập.

Ví dụ A giữ từ `[08:00:00, 08:02:00)`, B giữ từ `[08:00:01, 08:02:01)` trên chính `SU-06` thì có chồng lấn không hợp lệ. Ngược lại, A hết hiệu lực lúc 08:02:00, B được cấp bắt đầu đúng 08:02:00 là chuyển giao nối tiếp, không phải giữ trùng.

Quy ước khoảng **đóng đầu, mở cuối** nghĩa là đúng thời điểm hết hạn thì giữ chỗ cũ không còn quyền xác nhận. Cơ sở phải công bố và áp dụng cùng một quy ước tại mọi kênh.

### 4.3. Bất biến một thao tác chỉ tạo một tác động

Cùng mã thao tác trong cùng phạm vi, cùng nội dung nghiệp vụ và cùng chủ thể được phép chỉ được tạo tối đa một tác động cấp suất. Gửi lại không được:

- Trừ thêm năng lực.
- Tạo giữ chỗ thứ hai hoặc lịch hẹn thứ hai.
- Đổi người được giữ chỗ mà không có thao tác thay đổi riêng.
- Tự kéo dài hạn giữ chỗ tính từ lần gửi lại.
- Tự phát sinh thu tiền, chỉ định hoặc kết quả.

Đây là tính “gửi lại nhưng không làm lặp tác động”. Nó giải quyết gửi lặp cùng ý định, **không** thay thế bất biến sức chứa khi A và B là hai ý định khác nhau.

### 4.4. Bất biến chuyển trạng thái và bằng chứng

Một giữ chỗ chỉ được xác nhận nếu thuộc đúng ý định, đúng chủ thể được phép và còn hiệu lực tại quyết định xác nhận. Không thể dùng mã giữ chỗ đã hết hạn để lấy lại suất vừa được cấp cho người khác.

Mọi quyết định cấp, từ chối, hết hạn, giải phóng hoặc xác nhận phải có mã đối tượng liên quan, thời điểm có thẩm quyền, thứ tự quyết định và lý do. Thông báo gửi ra ngoài chỉ phản ánh quyết định đã được ghi nhận, không được tự biến thành một nguồn phân bổ thứ hai.

## 5. Hai ý định khác nhau và nhiều lần gửi của một ý định

### 5.1. Ba tầng định danh

| Tầng | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Ý định | Người đặt đang muốn thực hiện việc đặt nào? | `INT-A007` |
| Thao tác | Đang yêu cầu cấp giữ chỗ, xác nhận hay hủy? | `OP-A-HOLD-01`, sau đó `OP-A-CONFIRM-01` |
| Lần gửi | Đây là lần chuyển yêu cầu nào của thao tác đó? | `DLV-A-01`, `DLV-A-02` |

A gửi giữ chỗ hai lần do mạng chậm: ý định và thao tác giữ nguyên, chỉ mã lần gửi thay đổi. A xác nhận sau khi đã giữ chỗ: vẫn ý định cũ nhưng là thao tác xác nhận mới, phải tham chiếu giữ chỗ được cấp. Không được coi xác nhận là một lần gửi lại của thao tác cấp giữ chỗ, vì nội dung và tác động khác nhau.

Khóa nhận diện thao tác phải được ràng buộc với phạm vi cơ sở, quyền của người thao tác và nội dung nghiệp vụ đã chấp nhận. Biết mã tham chiếu không thay thế xác thực hay quyền truy cập.

### 5.2. Bảng phân loại

| Tình huống | Phân loại | Kết quả nghiệp vụ |
|---|---|---|
| A gửi lại `OP-A-HOLD-01`, cùng dữ kiện | Cùng thao tác, nhiều lần gửi | Trả tham chiếu kết quả cũ và trạng thái hiện tại; không cấp thêm |
| A và B dùng hai mã ý định riêng cho hai người | Hai ý định độc lập | Xét riêng, cùng chịu giới hạn sức chứa |
| Cùng một số điện thoại đặt cho hai thành viên gia đình | Chưa có căn cứ coi là gửi lặp | Xác minh người được đặt và ý định; không gộp vì trùng số liên hệ |
| Cùng mã thao tác nhưng thay `NB-FA-101` bằng người khác | Nội dung không khớp | Không thực hiện yêu cầu mới dưới mã cũ; yêu cầu làm rõ |
| Cùng mã thao tác nhưng đổi sang khung giờ khác | Nội dung không khớp | Dùng quy trình đổi lịch hoặc một ý định/thao tác mới được xác nhận |
| A chuyển từ cổng sang tổng đài để hỏi yêu cầu chưa rõ kết quả | Tra cứu/tiếp nối | Tra cứu ý định cũ sau xác minh quyền, không lập mới chỉ vì đổi kênh |
| A đã hết hạn và chủ động muốn thử đặt lại | Một lần xin cấp mới | Tạo thao tác mới có liên kết lịch sử; không hồi sinh quyền cũ |

Nếu hai kênh không có mã dùng chung, không được kết luận chắc chắn hai yêu cầu là cùng ý định chỉ vì trùng tên hoặc gần thời gian. Nhân viên phải xác minh, liên kết hoặc ghi nhận yêu cầu mới theo quy trình. Dù nhận diện gửi lặp chưa hoàn hảo, bất biến sức chứa vẫn phải ngăn hai quyền chiếm cùng suất cuối.

### 5.3. Trả lại kết quả cũ không có nghĩa trả trạng thái lỗi thời

Giả sử lần đầu đã cấp `H-A007`, nhưng phản hồi không đến người đặt. Lần gửi lại phải giúp họ nhận biết quyết định đó. Nếu lúc tra cứu giữ chỗ đã hết hạn, phản hồi phải nói rõ “đã từng được giữ đến 08:02:00, hiện đã hết hạn”, không chỉ phát lại câu “đang giữ chỗ”.

Cần phân biệt **kết quả quyết định ban đầu** với **trạng thái hiện tại**. Một lần gửi lại không tạo quyết định cấp mới, nhưng vẫn cần phản ánh đúng trạng thái tại lúc trả lời. Thời gian lưu khả năng tra cứu mã thao tác và thời hạn giữ chỗ là hai thời hạn khác nhau; trong ca học tập, lịch sử được giữ đủ cho toàn bộ kịch bản đối chiếu.

## 6. Luồng quyết định bảo toàn suất cuối

```mermaid
flowchart TD
    A["Nhận yêu cầu từ một kênh"] --> B["Kiểm tra quyền và nội dung hành chính"]
    B --> C{"Cùng thao tác đã được quyết định?"}
    C -- Có --> D["Trả tham chiếu cũ và trạng thái hiện tại"]
    C -- Không --> E["Đưa đến đầu mối quyết định năng lực chung"]
    E --> F["Xét lại thao tác, năng lực và hiệu lực tại quyết định chung"]
    F --> G{"Còn suất, đủ điều kiện và chưa cấp cho thao tác này?"}
    G -- Có --> H["Ghi một quyết định cấp suất cùng mã giữ và hạn hiệu lực"]
    G -- Không --> I["Trả quyết định cũ nếu đã có, hoặc ghi lý do không cấp"]
    H --> J["Phản hồi đúng quyền đã được ghi nhận"]
    I --> K["Phản hồi đúng kết quả và đề nghị lựa chọn phù hợp"]
```

Sơ đồ mô tả yêu cầu nghiệp vụ, không quy định công nghệ lưu trữ. “Đầu mối chung” nghĩa là mọi kênh tuân theo cùng một sự thật về năng lực, kể cả ứng dụng tự phục vụ, tổng đài và quầy tiếp nhận.

### 6.1. Điểm quyết định không được tách rời

Đặc tả cần yêu cầu việc kiểm tra suất còn lại và ghi nhận quyền chiếm suất tạo thành một quyết định nghiệp vụ không thể bị xen giữa bởi một quyết định cấp khác làm vượt sức chứa. Chỉ “kiểm tra lại trước khi lưu” là chưa đủ nếu hai yêu cầu vẫn có thể cùng dựa vào cùng một số dư cũ.

Cũng tại điểm quyết định chung phải kiểm tra lại mã thao tác: hai lần gửi có thể cùng đi qua bước tra cứu ban đầu khi chưa lần nào có kết quả. Chúng vẫn phải quy về một quyết định, không được cấp hai quyền chỉ vì cả hai lần tra cứu đều từng trả về “chưa có”. Những lần gửi đang cùng chờ được liên kết với thao tác đó; sau khi có quyết định, tất cả nhận cùng tham chiếu.

Trong ca chính:

1. A và B đều qua kiểm tra hành chính; cả hai đang chờ xét, chưa ai được hứa giữ chỗ.
2. Đầu mối chung xử lý thứ tự `Q-610`: cấp `H-A007` cho A trên `SU-06`; hạn hiệu lực 08:02:00.
3. Đầu mối chung xử lý `Q-611`: thấy số dư bằng 0; ghi B không được cấp vì hết suất.
4. Kênh của A hiển thị đúng mã giữ và hạn hiệu lực; kênh của B không hiển thị “giữ thành công”.

Không chọn người thắng dựa vào ai nhận tin nhắn trước hoặc ai trình ảnh chụp trước. Nếu không có hàng chờ/ưu tiên riêng, A có quyền theo thứ tự quyết định đã công bố; không phải vì A dùng cổng thay vì tổng đài.

### 6.2. Khi kết quả chưa rõ

Quá thời gian chờ phản hồi ở màn hình không đồng nghĩa yêu cầu thất bại. Giao diện nên tách:

- **Đang xử lý/chưa xác định kết quả:** chưa được hứa suất, cần tra cứu thao tác cũ.
- **Được giữ chỗ:** có mã, chủ thể, khung giờ và hạn hiệu lực.
- **Không được cấp:** có quyết định và lý do.

Khi không xác minh được nguồn năng lực chung, chính sách giả lập là không hứa suất cuối từ bản sao chưa cập nhật. Có thể ghi nhận nhu cầu chờ xử lý nhưng phải nói rõ nhu cầu đó chưa chiếm suất. Đây là một lựa chọn vận hành cần được chủ cơ sở chấp nhận, không phải kết luận áp dụng cho mọi hệ thống.

## 7. Sản phẩm mẫu: đối soát trọn vòng giữ chỗ và xác nhận

Sản phẩm đầu ra cho ca `CS-MINH-AN` là bảng diễn tiến, biên bản kết quả và bộ tiêu chí nghiệm thu dưới đây. Đầu vào giữ nguyên mục 3: hai ý định hợp lệ, cùng xin một suất cuối của `SL-007`, không thu tiền và không tự đưa người bị từ chối vào danh sách chờ. Các mã kết quả là nhãn nghiệp vụ giả lập, không phải đặc tả tích hợp hay hướng dẫn tác động vào hệ thống thật.

### 7.1. Bảng diễn tiến và kết quả đối chiếu

Mọi thời điểm trong bảng là ngày 12/04/2027, UTC+07:00. Thứ tự quyết định là bằng chứng phân xử; các lần xem màn hình chỉ là bối cảnh.

| Thời điểm | Sự kiện/đối tượng | Quyết định đã ghi nhận | B | H | R |
|---|---|---|---:|---:|---:|
| 07:59:58 | Hai kênh cùng xem `SL-007` | Chưa phát sinh quyền mới | 5 | 0 | 1 |
| 08:00:00 | A, `Q-610`, `OP-A-HOLD-01` | Cấp `H-A007`, hiệu lực đến 08:02:00 | 5 | 1 | 0 |
| 08:00:00 | B, `Q-611`, `OP-B-HOLD-01` | `NO_CAPACITY`, không có mã giữ chỗ | 5 | 1 | 0 |
| 08:00:05 | A gửi lại cùng thao tác vì mất phản hồi | Trả `H-A007`, không đổi hạn | 5 | 1 | 0 |
| 08:01:20 | A gửi `OP-A-CONFIRM-01`, tham chiếu `H-A007` | Tạo `APT-A007`, chuyển quyền từ giữ sang xác nhận | 6 | 0 | 0 |
| 08:01:25 | A gửi lại cùng thao tác xác nhận | Trả `APT-A007`, không tạo lịch hẹn khác | 6 | 0 | 0 |
| 08:02:00 | Kiểm tra hạn giữ chỗ cũ | Không giải phóng suất đã chuyển sang `APT-A007` | 6 | 0 | 0 |

Một tác vụ dọn giữ chỗ đến muộn không được giải phóng suất đang thuộc lịch hẹn đã xác nhận. Nó phải nhận biết giữ chỗ đã được chuyển, không chỉ dựa vào việc đồng hồ đã vượt hạn cũ.

Kết quả cuối ca chính phải đối chiếu được:

- Hai ý định đặt, nhưng chỉ một quyết định cấp giữ chỗ mới.
- Một giữ chỗ lịch sử `H-A007`, trạng thái đã chuyển sang xác nhận.
- Một lịch hẹn mới `APT-A007`; tổng lịch hẹn còn chiếm suất là 6.
- B không có giữ chỗ, không có lịch hẹn từ yêu cầu thất bại và không bị tự động ghi vào danh sách chờ.
- Gửi lại thao tác giữ chỗ và xác nhận đều không làm thay đổi số lượng cấp phát.
- Không phát sinh lượt khám, chỉ định, kết quả hay khoản thu từ các thao tác trong ca này.

### 7.2. Bộ tiêu chí nghiệm thu hoàn chỉnh

| Mã | Given: trạng thái đã biết | When: sự kiện nghiệp vụ | Then: kết quả và bằng chứng bắt buộc |
|---|---|---|---|
| AC-01 | `C=6, B=5, H=0`; A/B đều hợp lệ; cả hai đã được tiếp nhận và đang chờ xét trước phản hồi cuối | Đầu mối phân xử A ở `Q-610`, B ở `Q-611` | Chỉ A được `H-A007`; B nhận `NO_CAPACITY`; sau từng quyết định `B+H=6`, không có hai quyền cùng hiệu lực trên `SU-06` |
| AC-02 | Đã cấp `H-A007`, phản hồi đầu chưa đến A | A gửi lại `OP-A-HOLD-01` lúc 08:00:05 với cùng dữ kiện | Trả cùng mã và hạn 08:02:00; số quyết định cấp mới vẫn là 1; liên kết các lần gửi để tra soát |
| AC-03 | A có quyền với `H-A007`, còn hiệu lực tại 08:01:20 | Quyết định xác nhận `OP-A-CONFIRM-01` được ghi nhận | Tạo duy nhất `APT-A007`; `H` từ 1 thành 0, `B` từ 5 thành 6; giữ chỗ lịch sử liên kết đến lịch hẹn, không có khoảng giải phóng cho kênh khác |
| AC-04 | `OP-A-CONFIRM-01` đã có kết quả là `APT-A007` | Có lần gửi lại lúc 08:01:25 | Trả cùng lịch hẹn và trạng thái hiện tại; số lịch hẹn mới vẫn là 1, số lượt khám mới là 0 |
| AC-05 | `H-A007` đã chuyển thành lịch hẹn xác nhận | Đến 08:02:00, công việc rà hạn xem lại giữ chỗ cũ | Không giải phóng quyền của `APT-A007`; kết thúc `B=6, H=0, R=0`; không tự thu tiền hoặc ghi quyền lợi bảo hiểm |

Biên bản cuối ca ghi: `INT-A007 → H-A007 → APT-A007`; `INT-B007 → NO_CAPACITY`; `SU-06 → APT-A007`; khoản phải thu người bệnh = 0 đồng, khoản phải thu bảo hiểm = 0 đồng, đã thu = 0 đồng từ luồng này. Nhân viên chỉ gửi B thông báo hết suất, không gửi định danh hay lịch sử của A.

### 7.3. Vì sao chọn thiết kế này?

1. **Một phạm vi năng lực chung:** Cổng và tổng đài cùng chịu `C=6`, tránh hai số dư riêng đều hứa suất cuối. Bằng chứng là chuỗi quyết định có trạng thái trước/sau, không phải ảnh chụp “còn chỗ”.
2. **Phân xử ý định tách khỏi nhận diện gửi lại:** A/B có hai ý định nên phải xét theo thứ tự đã công bố; các lần gửi lại của A chỉ tra quyết định cũ. Nếu gộp hai vấn đề này, có thể bỏ sót tranh chấp suất dù không có thao tác nào bị lặp.
3. **Chuyển quyền thay vì cộng thêm hoặc thả tạm:** Xác nhận chuyển quyền từ `H-A007` sang `APT-A007` trong cùng quyết định, bảo toàn cả số lượng và liên kết lịch sử. Nhờ đó việc rà hạn về sau không làm rảnh giả suất đã xác nhận.
4. **Ngoại lệ được xử lý bằng hiệu lực và thẩm quyền:** Nếu A chưa xác nhận đúng hạn thì áp dụng nhánh độc lập ở mục 8, không ghép với kết quả đã xác nhận của mục 7. Nếu có hai quyền thật chồng lấn thì chuyển quy trình mục 9, không tự chọn hủy người nhận tin chậm hơn.

## 8. Nhánh hết hạn: không biến quyền cũ thành quyền mới

Đây là **nhánh độc lập**, khởi đầu lại từ dữ kiện `B = 5`, `H = 0`, `R = 1`, không cộng dồn với lịch hẹn đã xác nhận trong ca chính.

| Thời điểm | Sự kiện | Kết quả đúng |
|---|---|---|
| 08:00:00 | A được cấp `H-A007` | Có hiệu lực trong `[08:00:00, 08:02:00)` |
| 08:02:00 | Đạt đúng hạn; A chưa xác nhận | Quyền tạm giữ không còn hiệu lực |
| 08:02:00 | B chủ động gửi thao tác mới `OP-B-HOLD-02`, sau thứ tự giải phóng có hiệu lực | B được cấp `H-B008` nếu không có yêu cầu ưu tiên hơn theo chính sách |
| 08:02:01 | A yêu cầu xác nhận `H-A007` | Từ chối vì hết hạn; không lấy lại suất của B |
| 08:02:02 | A gửi lại `OP-A-HOLD-01` | Trả lịch sử giữ chỗ đã hết hạn, không gia hạn |

Nếu thao tác xác nhận của A đã đến đầu mối từ 08:01:59 nhưng chỉ được quyết định lúc 08:02:00, chính sách giả lập xét **thời điểm quyết định**, nên không xác nhận. Nếu cơ sở muốn bảo lưu theo thời điểm tiếp nhận thì phải thiết kế quy tắc khác, xác định cách tạm giữ năng lực trong hàng đợi và bằng chứng thời gian tương ứng. Không trộn hai chính sách để chọn kết quả thuận tiện cho từng trường hợp.

Dọn nhãn “đang giữ” trên bản ghi có thể chậm, nhưng quyết định cấp mới phải xét hiệu lực thật và ghi nhận việc chuyển giao quyền. Không đếm tất cả bản ghi có nhãn giữ chỗ mà bỏ qua khoảng hiệu lực; cũng không giải phóng hai lần vì hai nơi cùng thấy một mã hết hạn.

## 9. Phát hiện dữ liệu đã bị cấp trùng

### 9.1. Dấu hiệu nghi ngờ và bằng chứng xác nhận

Hai màn hình cùng có dòng “giữ thành công” là tín hiệu cần tra soát, chưa đủ để tự ý hủy một người. Cần kiểm tra liệu đó là cùng một mã bị hiển thị hai lần, một thông báo cũ sau hết hạn hay hai quyền độc lập thực sự.

Bộ bằng chứng tối thiểu gồm:

| Nhóm dữ liệu | Trường cần đối chiếu |
|---|---|
| Phạm vi năng lực | Cơ sở, lịch, khung giờ, phiên bản sức chứa, đơn vị suất nếu có |
| Nhận diện yêu cầu | Mã ý định, mã thao tác, mã lần gửi, người được đặt, người thao tác, kênh |
| Quyền được cấp | Mã giữ chỗ/lịch hẹn, số suất, hiệu lực từ/đến, trạng thái chuyển đổi |
| Quyết định | Thứ tự, thời điểm có thẩm quyền, kết quả, lý do, tham chiếu quyết định trước |
| Phản hồi | Nội dung đã hiển thị/gửi, thời điểm, mã quyết định mà thông báo phản ánh |
| Giải phóng/chuyển quyền | Ai thực hiện, căn cứ, đối tượng nguồn/đích và thời điểm hiệu lực |

Để phát hiện giữ trùng, tái dựng trạng thái tại **cùng một thời điểm hoặc ranh giới quyết định**, không ghép số lịch hẹn của 08:01 với số giữ chỗ của 08:03. Kiểm tra những khoảng có `B + H > C` hoặc cùng `SU-06` có hai quyền chồng lấn.

Ví dụ dữ liệu lỗi giả lập: `H-A007` và `H-B007` đều có quyền hiệu lực từ 08:00:00 đến 08:02:00 trên `SU-06`, trong khi năm suất còn lại vẫn đang được đặt. Tại 08:00:30, `B = 5`, `H = 2`, `C = 6`; đó là cấp trùng thật. Nếu `H-B007` chỉ là bản sao hiển thị của chính `H-A007`, số dòng bằng 2 nhưng số quyền thực vẫn bằng 1; cần sửa hiển thị/liên kết chứ không hủy hai lịch hẹn.

### 9.2. Quy trình xử lý khi chưa thể tin số dư

1. Đánh dấu khung giờ cần đối soát; tạm ngừng cấp thêm theo quyền vận hành được phê duyệt, không xóa các bằng chứng đang có.
2. Xác minh nguồn quyết định và trình tự, kiểm tra liệu có chuyển quyền hợp lệ hay tăng sức chứa đã được phê duyệt trước đó.
3. Điều phối viên có thẩm quyền chọn phương án xử lý theo chính sách đã công bố; không để từng kênh tự tuyên bố người của mình được ưu tiên.
4. Ghi quyết định khắc phục và liên kết đến cả hai quyền cũ; không sửa ngầm lịch sử thành “chưa từng giữ”.
5. Thông báo cho từng người đúng phạm vi thông tin họ được biết, đưa phương án giờ khác hoặc chờ nếu được đồng ý.
6. Đối chiếu lại năng lực, lịch hẹn, thông báo và mọi giao dịch có liên quan trước khi mở cấp lại.

Nếu nhật ký thiếu bằng chứng xác định ai được cấp hợp lệ trước, phải ghi nhận chưa xác định được; không coi dấu thời gian trên điện thoại hay số thứ tự dòng xuất ra là căn cứ thay thế. Việc khắc phục một cam kết đã hứa là quyết định của vai trò chịu trách nhiệm, không phải thao tác xóa dữ liệu tự động.

Không “sửa” vi phạm bằng cách tăng sức chứa sau sự cố mà không có phê duyệt năng lực thực. Nếu thực sự có quyết định bổ sung nguồn lực, phải lưu người duyệt, thời điểm hiệu lực và phiên bản mới; phiên bản mới không xóa vi phạm ở thời điểm cũ.

## 10. Ranh giới quyền truy cập và trách nhiệm tài chính

### 10.1. Ai được nhìn thấy và quyết định gì?

| Vai trò giả lập | Được thực hiện | Không được tự thực hiện |
|---|---|---|
| Người đặt | Xem trạng thái ý định thuộc quyền của mình; xác nhận hoặc hủy theo điều kiện | Xem danh tính người đang giữ suất khác |
| Tổng đài/quầy | Tra cứu đúng hồ sơ, tiếp nối yêu cầu sau xác minh, hỗ trợ giờ khác | Dùng mã tham chiếu để bỏ qua kiểm tra quyền; tạo thêm suất ngoài chính sách |
| Điều phối lịch | Xem lịch và dấu vết phân bổ thuộc phạm vi phụ trách; xử lý sai lệch được phân quyền | Xóa dấu vết cấp trùng để làm đẹp số liệu |
| Người phê duyệt năng lực | Phê duyệt thay đổi sức chứa có căn cứ | Hồi tố thay đổi để che lỗi đã xảy ra |
| Thu ngân/đối soát | Tra cứu giao dịch liên quan trong phạm vi tài chính | Tự coi thanh toán là quyền vượt sức chứa |

Thông báo cho B có thể là “Khung giờ vừa hết suất. Yêu cầu của bạn chưa được giữ chỗ”. Không cần cho B biết mã hồ sơ, tên hoặc thông tin khác của A. Nhật ký vận hành cũng chỉ nên chứa dữ liệu cần để truy nguyên, không sao chép nội dung kết quả dịch vụ vào hồ sơ tranh chấp suất.

### 10.2. Không suy ra nghĩa vụ viện phí từ một giữ chỗ

Trong toàn bộ ca chính, cơ sở không thu tiền ở bước này. Số phải thu của người bệnh, số phải thu của bên bảo hiểm và số đã thu đều bằng **0 đồng từ các thao tác giữ/xác nhận được mô tả**. Đây không phải kết luận rằng dịch vụ sau này miễn phí hoặc bên bảo hiểm sẽ chi trả.

Nếu quy trình khác có đặt cọc, cần đặc tả riêng mối liên hệ giữa quyền chiếm suất và giao dịch. Thanh toán đã ghi nhận nhưng không cấp được lịch là trường hợp phải đối soát; không được tự tạo lịch thứ hai để “khớp tiền”. Phân biệt số đã thu, số phải hoàn, số đã hoàn và người chịu phần phí theo chính sách được duyệt.

Hủy dịch vụ đã thu tiền cũng không đồng nghĩa hủy lịch hẹn hoặc giải phóng suất trong mọi trường hợp. Phải xác định đối tượng hủy và tác động năng lực. Tương tự, điều chỉnh kết quả có phiên bản không phải lý do tự thay đổi quyền giữ lịch; các luồng liên kết nhưng không đồng nhất.

## 11. Các tình huống cần đưa vào nghiệm thu nghiệp vụ

Đây là các ca mô phỏng trên dữ liệu thử được cho phép, không phải chỉ dẫn tạo tải bất thường hay can thiệp vào hệ thống đang phục vụ thật.

| Ca | Dữ kiện khác biệt | Kết quả cần chứng minh |
|---|---|---|
| Hai ý định cùng xin suất cuối | A/B hợp lệ, hai kênh, cùng `SL-007` | Đúng một quyền mới; yêu cầu còn lại không được cấp; `B + H <= 6` ở mọi quyết định |
| Gửi lại sau mất phản hồi | Cùng `OP-A-HOLD-01`, nhiều mã lần gửi | Cùng `H-A007`, cùng hạn; không thêm quyền |
| Gửi lại sau xác nhận | Cùng `OP-A-CONFIRM-01` | Cùng `APT-A007`; không thêm lịch hẹn/lượt khám |
| Cùng mã, khác dữ kiện | Đổi người hoặc khung giờ dưới mã thao tác cũ | Không cấp theo dữ kiện mới; nêu lỗi không khớp |
| Xác nhận đúng hạn cuối | Quyết định ở 08:02:00 | Hết quyền theo quy ước khoảng hiệu lực của bài |
| Giải phóng rồi cấp lại | A hết hạn, B gửi thao tác mới | Không có thời gian quyền A và B chồng lấn |
| Gửi hủy lặp | Cùng thao tác hủy hợp lệ được gửi lại | Chỉ một lần giải phóng; số dư không tăng thêm lần nữa |
| Dọn giữ chỗ sau khi đã xác nhận | Hạn cũ đến sau khi tạo `APT-A007` | Không giải phóng suất đang được lịch hẹn chiếm |
| Một người có hai hồ sơ nghi trùng | Hai mã hồ sơ cần xác minh | Không tự gộp/xóa lịch sử; vẫn bảo vệ suất cuối |
| Bản sao hiển thị cập nhật chậm | B vẫn thấy “còn 1” sau quyết định của A | Bị từ chối tại nguồn quyết định; thông báo rõ, không hứa trước |
| Mất khả năng xác minh quyết định | Không đọc được trạng thái có thẩm quyền | Chưa cam kết suất; tra cứu thao tác cũ trước khi thử mới |
| Hai quyền thực sự chồng lấn | Nhật ký giả lập lỗi có `B + H = 7` | Phát hiện, giữ chứng cứ, chuyển xử lý đúng thẩm quyền |

Để kết luận ca hai ý định đã được kiểm chứng, cần thấy cả hai yêu cầu đã được tiếp nhận trước khi trả kết quả cuối, thứ tự phân xử của đầu mối chung và trạng thái trước/sau từng quyết định. Chỉ chạy xong A rồi mới bắt đầu B chưa đủ chứng minh tình huống hai yêu cầu đang cùng chờ xét.

Bằng chứng nghiệm thu nên gồm danh sách ý định, các lần gửi, quyền chiếm suất hiệu lực, lịch hẹn mới, chuỗi quyết định và phản hồi của từng kênh. Số thông báo không được dùng thay số quyền: một thông báo gửi hai lần không phải hai lần cấp, và một lần gửi thông báo thất bại cũng không tự hủy quyền đã cấp.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cả hai đều bấm lúc còn chỗ nên nhận cả hai | Nhầm thông tin hiển thị với quyền được cấp, làm `B+H>C` | Chốt phân xử tại đầu mối chung; với ca chính chỉ cấp `H-A007`, trả B hết suất |
| Dùng mã chống gửi lặp để giải quyết mọi đặt trùng | A/B có mã khác nhau, quy tắc gửi lại không bảo vệ số dư chung | Nghiệm thu riêng hai điều kiện: một thao tác không lặp tác động và mọi ý định cùng chịu bất biến sức chứa |
| Tự gộp yêu cầu vì cùng tên/số điện thoại | Có thể là người đại diện hoặc hai nhu cầu thật; gộp nhầm làm mất quyền và lịch sử | Xác minh người được đặt cùng ý định; chỉ xử lý hồ sơ nghi trùng theo quy trình có phê duyệt, giữ tham chiếu cũ/mới |
| Không thấy phản hồi thì lập mới từ đầu | Quyết định cấp có thể đã tồn tại; mã mới làm phát sinh hai cam kết | Tra cứu thao tác cũ sau xác minh quyền; nếu chưa có kết quả chắc chắn thì thông báo đang xử lý, chưa hứa suất |
| Coi đồng hồ màn hình là bằng chứng đã giải phóng | Nhầm đồng hồ kênh với thời điểm quyết định có thẩm quyền; dễ gia hạn hoặc chuyển quyền sai | Xét khoảng hiệu lực đóng đầu, mở cuối tại đầu mối chung; đúng 08:02:00 giữ chỗ của A đã hết quyền nếu chưa chuyển xác nhận |
| Sau xác nhận vẫn tính giữ chỗ cũ thêm một suất | Đếm hai bản ghi thay hai quyền không giao nhau, gây đầy giả; dọn hạn sai còn có thể giải phóng lịch đã xác nhận | Chuyển `H-1, B+1` cùng quyết định và liên kết giữ chỗ với lịch hẹn; công việc rà hạn chỉ xử lý quyền chưa chuyển |
| Chỉ kiểm tra không vượt sức chứa rồi kết luận đúng | Bỏ qua tính đúng của phân xử, thời hạn, lý do và quyền truy cập; vẫn có thể từ chối cả hai hoặc lộ danh tính | Kiểm thêm đúng một bên được cấp khi còn một suất và đủ điều kiện, hạn không đổi khi gửi lại, nội dung thông báo không chứa người cạnh tranh |
| Xóa bản ghi thừa để hết sự cố | Mất dấu vết cam kết và không giải thích được thông báo/tiền liên quan | Giữ chứng cứ; người có thẩm quyền ra quyết định khắc phục có liên kết cả hai quyền cũ, rồi đối soát trước khi mở cấp lại |

## Bài thực hành

Năm bài dưới đây là **năm bộ dữ liệu độc lập**, không cộng dồn vào ca `SL-007`; các mốc giờ trong mỗi bộ thuộc cùng một ngày giả lập, UTC+07:00. Chỉ lập bảng quyết định và biên bản từ dữ liệu giả lập được giao; không gửi yêu cầu vào hệ thống đang phục vụ, không tạo tải hay tìm cách tái hiện lỗi kỹ thuật.

### Bài 1. Đếm quyền thay vì đếm dòng

**Đầu vào:** Khung giờ `TH-01` có `C=4`, hai lịch hẹn xác nhận vẫn chiếm suất. Hai bản ghi giữ chỗ chưa chuyển xác nhận: `H-11` có hiệu lực `[09:08:00, 09:11:00)`, `H-12` có hiệu lực `[09:07:00, 09:10:00)`. Mọi mốc cùng ngày, UTC+07:00; hai bản ghi trên màn hình đều còn nhãn “đang giữ”.

**Yêu cầu đầu ra:** Tính `B, H, R` tại 09:09:59 và đúng 09:10:00; nêu số suất có thể xét cấp lúc 09:10:00 và bằng chứng cần kiểm tra trước khi hứa cho người mới.

### Bài 2. Phân loại lần gửi sau mất phản hồi

**Đầu vào:** Lúc 10:00:00, thao tác `OP-X-HOLD` đã cấp `H-X` cho `NB-X` ở `TH-02`, hiệu lực đến 10:02:00; chủ thể yêu cầu đã được xác minh quyền. Có ba bản ghi cần đánh giá riêng: (a) 10:00:10, cùng mã thao tác và cùng nội dung; (b) 10:00:20, cùng mã thao tác nhưng khung giờ là `TH-03`; (c) 10:02:05, cùng mã và cùng nội dung ban đầu, `H-X` đã hết hạn mà chưa chuyển xác nhận.

**Yêu cầu đầu ra:** Lập bảng ba dòng gồm cách phân loại, phản hồi và số quyền mới được cấp; giải thích vì sao (c) không được trả đơn thuần “đang giữ”.

### Bài 3. Quyết định tại đúng hạn

**Đầu vào:** `TH-04` có `C=3`, hai lịch hẹn cố định. E được giữ suất cuối bằng `H-E` có hiệu lực `[11:00:00, 11:02:00)`. Yêu cầu xác nhận của E được tiếp nhận 11:01:59 nhưng quyết định ở 11:02:00; chính sách xét thời điểm quyết định như trong bài. Sau quyết định đó, F có ý định độc lập và thao tác cấp mới hợp lệ, được xét ngay tại cùng mốc 11:02:00 nhưng thứ tự sau. Không có ưu tiên hay yêu cầu khác.

**Yêu cầu đầu ra:** Viết hai dòng quyết định cho E/F, tính `B,H,R` sau mỗi dòng và nêu quan hệ hiệu lực giữa `H-E` với giữ chỗ mới của F. Không suy từ nhãn “đang giữ” cũ ra quyền còn hiệu lực.

### Bài 4. Đối soát thông báo và quyền chồng lấn

**Đầu vào:** Một bộ chứng cứ chuẩn bị sẵn cho `TH-05` có `C=5`, bốn lịch hẹn cố định. Hai quyền khác mã, `H-M` và `H-N`, cùng chiếm suất `SU-05`, cùng có hiệu lực `[13:00:00, 13:02:00)`, không phải hai dòng của cùng một quyền. M và N đều nhận thông báo thành công; bằng chứng hiện có chưa xác định được thứ tự cấp. Không có thu tiền hoặc thay đổi sức chứa được phê duyệt.

**Yêu cầu đầu ra:** Tính mức sử dụng tại 13:00:30, kết luận điều gì đã chắc chắn và điều gì chưa rõ; lập quy trình xử lý năm bước có vai trò chịu trách nhiệm cùng hai thông báo ngắn không tiết lộ người còn lại. Không tự chọn người bị hủy hoặc xóa bản ghi.

### Bài 5. Thiết kế nghiệm thu đầu-cuối

**Đầu vào:** `TH-06` có `C=2`, một lịch hẹn cố định, không giữ chỗ. Hai ý định độc lập P/Q cùng hợp lệ và cùng chờ xét trước phản hồi cuối; P đứng trước Q tại đầu mối chung. P được `H-P` lúc 14:00:00, hạn 14:02:00; quyết định xác nhận `OP-P-CONFIRM` lúc 14:01:00 tạo `APT-P`. Cùng thao tác xác nhận được gửi lại lúc 14:01:10; công việc rà hạn cũ xem lại `H-P` lúc 14:02:00. Luồng không thu tiền, không tiếp nhận lượt khám.

**Yêu cầu đầu ra:** Viết ít nhất bốn tiêu chí Given–When–Then phủ cấp suất, gửi lại xác nhận, rà hạn và quyền truy cập; kèm bảng cuối có số quyền giữ đang hiệu lực, tổng lịch hẹn chiếm suất, số lịch hẹn mới, số lượt khám mới và số tiền phải thu mỗi bên. Nêu vì sao hai yêu cầu hợp lệ không dẫn đến hai lịch hẹn mới.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Tại 09:09:59: `B=2, H=2, R=0`. Đúng 09:10:00: `H-12` hết hiệu lực, nên `B=2, H=1, R=1`. Có thể xét cấp tối đa một suất theo dữ kiện này, không phải tự động cấp: cần kiểm đúng nhóm năng lực, phiên bản sức chứa, trạng thái hiện tại của các quyền và thứ tự quyết định tại nguồn chung. Nhãn chưa cập nhật không kéo dài hiệu lực của `H-12`.

**Bài 2.**

| Bản ghi | Phân loại và phản hồi | Quyền mới |
|---|---|---:|
| (a) | Gửi lại cùng thao tác: trả `H-X`, vẫn hạn 10:02:00 | 0 |
| (b) | Nội dung không khớp thao tác: không cấp cho `TH-03`, yêu cầu làm rõ/khởi tạo thay đổi đúng quy trình | 0 |
| (c) | Trả quyết định cũ kèm trạng thái hiện tại: đã từng giữ `H-X`, nay hết hạn | 0 |

Ở (c), trả “đang giữ” có thể khiến người đặt tin rằng còn quyền xác nhận dù đã hết hạn. Muốn xin cấp lại phải có thao tác mới và được xét năng lực hiện tại; gửi lại không tự gia hạn.

**Bài 3.** Quyết định E tại 11:02:00 từ chối xác nhận do hết hiệu lực; `B=2, H=0, R=1`. Quyết định sau cấp cho F một giữ chỗ mới, ví dụ `H-F`, bắt đầu 11:02:00; `B=2, H=1, R=0`. Khoảng của E kết thúc mở tại 11:02:00 và khoảng của F bắt đầu đóng tại đó, nên không chồng lấn. Tiếp nhận trước hạn không đủ theo chính sách xét thời điểm quyết định đã công bố; không hồi sinh `H-E` để lấy suất của F.

**Bài 4.** Tại 13:00:30, `B=4, H=2`, tổng sử dụng 6 vượt `C=5` một suất, `R=-1` là tín hiệu vi phạm chứ không phải số dư được phép. Chắc chắn có hai quyền thật chồng lấn; chưa đủ bằng chứng để chọn quyền nào cần khắc phục. Năm bước phù hợp:

1. Điều phối viên được phân quyền đánh dấu cần đối soát và tạm ngừng cấp mới cho `TH-05` theo chính sách, giữ nguyên chứng cứ.
2. Người đối soát truy nguyên nhóm năng lực, khoảng hiệu lực, chuỗi quyết định, các lần gửi và thông báo; tìm bằng chứng thứ tự từ nguồn có thẩm quyền.
3. Nếu vẫn thiếu bằng chứng, ghi “chưa xác định thứ tự”; người chịu trách nhiệm vận hành phê duyệt phương án xử lý theo chính sách, không tự động hủy M/N.
4. Nhân viên có quyền liên hệ riêng từng người, lưu quyết định khắc phục liên kết cả `H-M` và `H-N`, đưa lựa chọn giờ khác/chờ khi có đồng ý.
5. Đối soát năng lực, lịch hẹn, thông báo và xác nhận không có giao dịch tiền trước khi người có thẩm quyền cho mở cấp lại.

Thông báo M: “Yêu cầu của bạn đang được đối soát do thông tin phân bổ chưa nhất quán. Bộ phận điều phối sẽ xác minh và cập nhật phương án theo quy trình.” Thông báo N cũng nêu đúng trạng thái yêu cầu của N, không nhắc tên/mã của M: “Chúng tôi đang xác minh trạng thái giữ chỗ của bạn. Bạn chưa cần tạo lại yêu cầu trong lúc chờ cập nhật.” Không được khẳng định đã hủy hay đã bảo đảm chỗ khi chưa có quyết định đó.

**Bài 5.** Một bộ tiêu chí đạt yêu cầu:

| Mã | Given | When | Then |
|---|---|---|---|
| TH6-01 | `C=2,B=1,H=0`; P/Q đều đã tiếp nhận, P trước Q | Phân xử hai ý định | P nhận `H-P`, Q không được cấp; `B=1,H=1,R=0`; chỉ một quyền mới |
| TH6-02 | `H-P` hợp lệ, còn hạn, đúng quyền | Xác nhận lúc 14:01:00 rồi gửi lại cùng `OP-P-CONFIRM` lúc 14:01:10 | Cả hai lần trả cùng `APT-P`; một lần chuyển quyền, `B=2,H=0,R=0`, chỉ một lịch hẹn mới |
| TH6-03 | `H-P` đã chuyển thành `APT-P` | Rà hạn giữ chỗ cũ lúc 14:02:00 | Không giải phóng suất của `APT-P`, số dư vẫn bằng 0 |
| TH6-04 | Q không có quyền xem ý định của P | Trả kết quả cho Q | Chỉ báo yêu cầu Q chưa được giữ do hết suất, không trả định danh hoặc mã giữ chỗ của P |

Bảng cuối:

| Chỉ tiêu | Giá trị sau rà hạn 14:02:00 |
|---|---:|
| Giữ chỗ đang hiệu lực | 0 |
| Tổng lịch hẹn chiếm suất | 2 |
| Lịch hẹn mới | 1 |
| Lượt khám mới | 0 |
| Phải thu người bệnh từ luồng này | 0 đồng |
| Phải thu bảo hiểm từ luồng này | 0 đồng |
| Đã thu từ luồng này | 0 đồng |

Hai yêu cầu đều đủ điều kiện xét nhưng chỉ còn một suất: tính hợp lệ không làm tăng năng lực. Gửi lại và rà hạn không tạo thêm tác động xác nhận hoặc giải phóng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ảnh chụp “còn 1 suất” không chứng minh người xem đã có quyền giữ chỗ?
2. Khi xác nhận một giữ chỗ, vì sao không được tính cả giữ chỗ lịch sử và lịch hẹn mới vào hai suất khác nhau?
3. Vì sao mã thao tác phải gắn với chủ thể được phép và dữ kiện, thay vì chỉ cần biết mã là được tra cứu/thay đổi?
4. “Tối đa một tác động cho cùng thao tác” khác gì với “tổng quyền không vượt sức chứa”?
5. Hai dòng “giữ thành công” có đủ để kết luận cấp trùng thật không? Cần đối chiếu thêm gì?
6. Vì sao thông báo gửi thất bại hoặc một khoản tiền đã thu không được tự biến thành quyết định giải phóng/cấp thêm suất?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Ảnh chỉ phản ánh một lần xem khả dụng có thể đã cũ; quyền giữ chỉ xuất hiện sau quyết định cấp có chủ thể, phạm vi và hạn hiệu lực. Các kênh phải tra cùng nguồn quyết định trước khi cam kết.
2. Quyền được chuyển chứ không nhân đôi: `H-1, B+1` cùng quyết định giữ tổng sử dụng không đổi. Bản ghi giữ chỗ lịch sử vẫn cần để truy nguyên nhưng không còn là quyền độc lập đang hiệu lực.
3. Mã là tham chiếu, không phải quyền truy cập. Ràng buộc chủ thể, cơ sở và dữ kiện ngăn truy xuất sai người hoặc dùng một thao tác cũ cho người/khung giờ khác; mỗi yêu cầu vẫn phải được kiểm tra quyền.
4. Quy tắc thứ nhất bảo vệ trước nhiều lần gửi cùng thao tác; quy tắc thứ hai bảo vệ giữa cả các ý định độc lập như A/B. Có thể đạt quy tắc thứ nhất mà vẫn cấp trùng suất cho hai mã khác nhau, nên cần cả hai.
5. Chưa đủ: có thể cùng quyền được hiển thị hai lần hoặc thông báo đã cũ. Cần xác định mã quyền độc lập, phạm vi năng lực, thời gian hiệu lực chồng lấn, chuyển trạng thái và `B+H` tại cùng ranh giới quyết định.
6. Gửi thông báo và ghi nhận tiền là các sự kiện liên quan nhưng không phải nguồn phân bổ năng lực. Phải giữ quyết định suất đã có, tra trạng thái và đối soát tiền theo chính sách; không tự hủy quyền vì mất tin nhắn hay tạo lịch thừa để khớp tiền.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định đúng cơ sở, lịch, khung giờ và phiên bản sức chứa; mọi kênh dùng chung phạm vi năng lực.
- [ ] Tách rõ ý định, thao tác, lần gửi, giữ chỗ, lịch hẹn và lượt khám; không tạo chỉ định/kết quả từ việc gửi lại.
- [ ] Có bằng chứng cả hai yêu cầu hợp lệ đã được tiếp nhận và cùng chờ xét trước phản hồi cuối, kèm thứ tự phân xử có thẩm quyền.
- [ ] Tính `B,H,R` sau từng quyết định; giữ chỗ và lịch hẹn không bị đếm trùng, không có quyền cùng suất chồng lấn.
- [ ] Kiểm chứng đúng một bên được cấp khi còn một suất và cả hai đủ điều kiện; bên còn lại nhận đúng lý do, không tự vào danh sách chờ.
- [ ] Kiểm chứng gửi lại giữ chỗ không đổi mã/hạn, gửi lại xác nhận không tăng lịch hẹn và sai dữ kiện dưới mã cũ không được thực hiện.
- [ ] Công bố khoảng hiệu lực, múi giờ, thời điểm xét hạn; có ca quyết định đúng hạn cuối và gửi lại sau hết hạn.
- [ ] Xác nhận chuyển quyền đúng một lần, công việc rà hạn hoặc hủy lặp không giải phóng thêm suất đã chuyển/đã giải phóng.
- [ ] Đối soát riêng số quyền, lịch hẹn, phản hồi và giao dịch; ca không thu tiền ghi rõ 0 đồng cho từng bên, không suy ra quyền lợi bảo hiểm.
- [ ] Thông báo không tiết lộ người cạnh tranh; tra cứu, xử lý cấp trùng và thay đổi sức chứa đều có vai trò được phân quyền, lưu dấu vết.
- [ ] Dữ liệu lỗi dùng cho nghiệm thu là giả lập được chuẩn bị sẵn; giữ chứng cứ, không có thao tác khai thác hay thử trên hệ thống thật.
- [ ] Phân biệt các lựa chọn giả lập của bài với nội dung chuẩn FHIR; các nguồn tham khảo chính thức được dẫn đúng phiên bản.

## 12. Kết luận

Phát hiện hai người cùng giữ chỗ cuối không phải chỉ tìm hai dòng lịch hẹn giống giờ. Cần xác định đúng nhóm năng lực, dựng lại các quyền chiếm suất trong cùng khoảng hiệu lực và kiểm tra bất biến `B + H <= C` tại từng quyết định.

Hai ý định hợp lệ phải được phân xử theo chính sách đã công bố; nhiều lần gửi của cùng một thao tác phải quy về một tác động. Bằng chứng tốt giải thích được ai từng được cấp quyền gì, từ lúc nào đến lúc nào, quyền đó đã chuyển hay hết hạn ra sao và từng kênh đã thông báo điều gì. Nhờ vậy cơ sở bảo toàn suất cuối mà không gộp nhầm người bệnh, tạo thừa lượt khám hoặc phát sinh nghĩa vụ viện phí không có căn cứ.

## Tài liệu tham khảo

- [HL7 FHIR R4, Appointment](https://hl7.org/fhir/R4/appointment.html): tham chiếu ranh giới lịch hẹn/lượt phục vụ và giới hạn của thông tin khả dụng.
- [HL7 FHIR R4, Slot](https://hl7.org/fhir/R4/slot.html): tham chiếu khoảng thời gian và khả năng phân bổ nhiều chỗ theo mô hình lịch.
- [HL7 FHIR R4, AppointmentStatus](https://hl7.org/fhir/R4/codesystem-appointmentstatus.html): tra định nghĩa `proposed`, `pending`, `booked`, `cancelled`, `waitlist` để phân biệt trạng thái chưa hoàn tất chấp thuận với lịch hẹn đã xác nhận; không mặc định ánh xạ giữ chỗ 120 giây sang một trạng thái FHIR.

Các nhãn `INT`, `OP`, `H`, thứ tự quyết định, bất biến năng lực và thời hạn 120 giây trong bài là mô hình nghiệp vụ giả lập. Ba nguồn trên hỗ trợ ranh giới tài nguyên và từ vựng trạng thái, không quy định sẵn thuật toán phân xử, chính sách hết hạn hay kiến trúc bảo đảm một lần tác động. Đã đối chiếu trực tiếp nội dung ba trang chính thức khi biên tập.
