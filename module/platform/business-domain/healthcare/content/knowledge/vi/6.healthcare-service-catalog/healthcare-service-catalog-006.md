# Gói dịch vụ và các thành phần được thực hiện độc lập

> **Trọng tâm bài học:** Thiết kế quan hệ gói–thành phần để một lần mua gói có thể được thực hiện qua nhiều lịch và lượt phục vụ mà vẫn đối chiếu được từng chỉ định, kết quả và khoản tiền. **Nguyên tắc cốt lõi:** Chốt phạm vi và giá tại thời điểm xác nhận, quản lý độc lập các trục lịch, thực hiện, kết quả và tài chính, rồi tổng hợp từ chi tiết thay vì dùng một trạng thái “đã xong” cho tất cả.

## Mục tiêu học tập

- Phân biệt gói danh mục, gói giao dịch và đơn vị thành phần với hồ sơ người bệnh, lịch, lượt phục vụ, chỉ định và kết quả.
- Thiết kế quy tắc chốt phiên bản, số lượng sử dụng và tổng hợp tiến độ khi thành phần hoàn tất, bị hủy hoặc được thay thế.
- Tính nghĩa vụ, tiền thực thu, tiền thu ròng và khoản còn phải hoàn theo từng bên trong ca hủy một phần gói đã thu tiền.
- Kiểm chứng đặt trùng lịch, yêu cầu hoàn lặp và xung đột giữa bắt đầu thực hiện với duyệt hủy bằng dữ liệu giả lập.
- Đặc tả kiểm soát quyền truy cập và lịch sử khi gộp hồ sơ trùng hoặc điều chỉnh kết quả đã phát hành mà không nhân đôi dịch vụ.

Một gói dịch vụ có thể được bán và thu tiền một lần nhưng các thành phần lại được đặt lịch, tiếp nhận, thực hiện, trả kết quả hoặc hủy ở những thời điểm khác nhau. Vì vậy, một dòng “gói đã thanh toán” không đủ để biết người bệnh đã sử dụng dịch vụ nào, còn chờ gì và bên nào còn phải trả bao nhiêu.

Bài học thuộc phạm vi phân tích nghiệp vụ vận hành cơ sở y tế: từ danh mục gói đến chỉ định dịch vụ, theo dõi thực hiện, kết quả và đối chiếu viện phí. Mục tiêu là thiết kế được gói vừa giữ quan hệ tổng thể, vừa quản lý từng thành phần độc lập mà không mất dấu nghiệp vụ hoặc thu, hoàn tiền sai. Không đề cập lựa chọn dịch vụ cho một bệnh cụ thể, diễn giải kết quả, chẩn đoán hay điều trị.

Tất cả mã, giá, quy tắc và tình huống bên dưới là **giả lập để học tập**. Quy tắc giá và phần bảo hiểm chịu trong ví dụ không đại diện cho quyền lợi hay quy định của bất kỳ chương trình bảo hiểm nào.

## 1. Gói là một cam kết tổng thể, không phải một lần thực hiện duy nhất

### 1.1. Ba lớp cần tách

**Gói trong danh mục** mô tả cơ sở đang cung cấp những gì: mã gói, phiên bản, thời gian áp dụng, các thành phần, số lượng, điều kiện sử dụng và cách tính tiền.

**Gói đã mở cho người bệnh** là một giao dịch cụ thể, có mã riêng và chốt phiên bản danh mục tại thời điểm xác nhận. Nó ghi nhận phạm vi dịch vụ đã thỏa thuận, người sử dụng, các bên chịu tiền và những điều chỉnh sau đó.

**Thành phần của gói đã mở** là từng đơn vị công việc được theo dõi. Thành phần có mã chỉ định, lịch, đơn vị thực hiện, trạng thái, giá phân bổ và liên kết kết quả riêng. Khi gói gồm hai lần của cùng một dịch vụ, phải phân biệt hai lần sử dụng chứ không chỉ đánh dấu một ô “đã làm”.

Ví dụ: danh mục `G-01/v3` gồm ba dịch vụ. Gói giao dịch `GDG-801` của người bệnh `BN-101` sinh ba thành phần `TP-01`, `TP-02`, `TP-03`. Một thành phần hoàn tất không khiến hai thành phần còn lại tự hoàn tất.

### 1.2. Những đối tượng dễ bị đồng nhất sai

| Đối tượng | Trả lời câu hỏi | Không nên dùng thay cho |
|---|---|---|
| Hồ sơ người bệnh | Đây là ai, liên kết nhận diện nào đang có hiệu lực? | Lịch hẹn, lượt khám hoặc một lần mua gói |
| Lịch hẹn | Dự kiến ai sử dụng nguồn lực nào vào lúc nào? | Bằng chứng đã tiếp nhận hoặc đã thực hiện |
| Lượt khám/lượt phục vụ | Một lần cơ sở tiếp nhận và phục vụ người bệnh là lần nào? | Toàn bộ quá trình sử dụng gói qua nhiều lần đến |
| Gói giao dịch | Phạm vi dịch vụ và thỏa thuận tài chính tổng thể nào đang được quản lý? | Một chỉ định duy nhất hoặc một kết quả duy nhất |
| Chỉ định dịch vụ | Thành phần công việc cụ thể nào được yêu cầu thực hiện? | Kết quả hoặc chứng từ thu tiền |
| Kết quả | Đầu ra nào của chỉ định, ở phiên bản nào đã được phát hành? | Trạng thái thanh toán của chỉ định |
| Chứng từ tài chính | Khoản phải thu, đã thu, điều chỉnh hoặc hoàn nào đã được ghi nhận? | Trạng thái thực hiện chuyên môn |

Một người bệnh có thể có nhiều gói. Một gói có thể trải qua nhiều lượt phục vụ. Một lượt phục vụ có thể chứa dịch vụ trong gói và dịch vụ ngoài gói. Không được suy ra “cùng người bệnh, cùng ngày” là cùng giao dịch.

### 1.3. “Độc lập” có giới hạn rõ ràng

Thành phần độc lập về việc giao việc, xếp lịch, cập nhật tiến độ và quản lý kết quả. Điều đó **không** có nghĩa là:

- Nhân viên nào cũng được khởi tạo, thực hiện hay xem mọi thành phần.
- Mỗi thành phần luôn được bán lẻ, thay thế hoặc hủy tùy ý.
- Không cần kiểm tra điều kiện tiếp nhận, nguồn lực và phê duyệt.
- Có thể bỏ qua điều kiện phụ thuộc đã được cơ sở phê duyệt.
- Hủy thành phần nào thì tùy tiện lấy giá bán lẻ của nó để hoàn tiền.

BA ghi nhận điều kiện nghiệp vụ từ bên có thẩm quyền. Hệ thống không tự suy luận một thành phần đã làm là đủ để thay cho thành phần khác.

## 2. Cấu hình danh mục để có thể vận hành thật

### 2.1. Thông tin của một phiên bản gói

| Nhóm thông tin | Nội dung cần làm rõ |
|---|---|
| Nhận diện | Mã gói ổn định, số phiên bản, tên hiển thị, trạng thái được phép mở mới |
| Hiệu lực bán | Khoảng ngày được xác nhận giao dịch mới, đơn vị/cơ sở được sử dụng |
| Phạm vi sử dụng | Thời hạn sử dụng sau khi mở gói, quy tắc gia hạn, có cho sử dụng qua nhiều lần đến không |
| Thành phần | Mã dịch vụ và phiên bản liên quan, số lượng, đơn vị tính, bắt buộc hay tùy chọn |
| Điều phối | Đơn vị tiếp nhận/thực hiện, loại nguồn lực cần giữ, thời lượng dự kiến cho đặt lịch |
| Phụ thuộc | Thành phần nào được đặt lịch hoặc bắt đầu sau sự kiện nào, ai được phê duyệt ngoại lệ |
| Tài chính | Giá gói, cách phân bổ xuống thành phần, giảm giá, bên chịu tiền, điều kiện điều chỉnh |
| Hủy và thay thế | Khi nào được hủy, quyền phê duyệt, cách tính lại tiền, quan hệ với thành phần thay thế |
| Kết quả | Thành phần nào có đầu ra cần phát hành, nơi quản lý, vai trò được duyệt và phát hành |

Hiệu lực bán và thời hạn sử dụng là hai khái niệm khác nhau. Ngừng bán `v3` không tự hủy các gói `v3` đã xác nhận. Ngược lại, một gói được mua trong thời gian bán hợp lệ vẫn có thể hết hạn sử dụng theo thỏa thuận của chính giao dịch đó.

### 2.2. Số lượng, lựa chọn và dịch vụ bổ sung

Nếu một thành phần có số lượng hai, có thể sinh hai đơn vị thực hiện hoặc quản lý một dòng có sổ theo dõi từng lần. Dù chọn cách nào, phải trả lời được lần thứ nhất đã hoàn tất, lần thứ hai chưa làm, mỗi lần gắn với lịch nào và được phân bổ bao nhiêu tiền. Tổng số lần hợp lệ không được vượt số lượng đã xác nhận, trừ khi có điều chỉnh được phê duyệt.

Với gói “chọn một trong hai dịch vụ”, cần chốt lựa chọn trước thời điểm mà cơ sở quy định. Khi đã chốt, đó là nghĩa vụ của gói giao dịch, không còn là một dòng tùy chọn vô danh. Nếu đổi lựa chọn, giữ lịch sử trước/sau và hủy hoặc giải phóng lịch cũ đúng quy trình.

Dịch vụ phát sinh ngoài phạm vi gói phải được nhận diện là **ngoài gói**, có chỉ định và giá riêng. Không lặng lẽ đưa vào gói rồi tăng tiền phải trả. Ngược lại, không sinh thêm một dòng thu riêng cho thành phần đã nằm trong giá gói.

### 2.3. Chốt phiên bản khi xác nhận

Khi xác nhận gói, lưu bản chụp nghiệp vụ gồm phiên bản, thành phần đã chọn, số lượng, giá, phân bổ và điều kiện sử dụng. Sửa danh mục ngày hôm sau không được tự đổi số tiền hay xóa thành phần của giao dịch đã mở.

Nếu cần chuyển gói đang dùng sang cấu hình khác, đó là một nghiệp vụ điều chỉnh có thẩm quyền: ghi lý do, phạm vi thay đổi, ảnh hưởng lịch/kết quả/tài chính và xác nhận cần thiết. Không chỉ sửa khóa tham chiếu từ `v3` thành `v4`.

## 3. Trạng thái thành phần: theo dõi những trục khác nhau

### 3.1. Trục thực hiện

Một mô hình tối thiểu cho từng đơn vị thành phần:

| Trạng thái | Ý nghĩa vận hành |
|---|---|
| `CHUA_BAT_DAU` | Đã có chỉ định hợp lệ nhưng chưa ghi nhận bắt đầu thực hiện |
| `DANG_THUC_HIEN` | Đơn vị có trách nhiệm đã nhận và bắt đầu công việc |
| `TAM_DUNG` | Công việc chưa kết thúc, đang chờ xử lý một vướng mắc được ghi rõ |
| `HOAN_TAT` | Đã thỏa điều kiện hoàn tất thực hiện của thành phần |
| `DA_HUY` | Đã kết thúc bằng một quyết định hủy hợp lệ, không được thực hiện tiếp trên dòng này |

Các bước như tiếp nhận, phân công hoặc xác nhận điều kiện có thể được cơ sở tách chi tiết hơn. Điều quan trọng là xác định rõ sự kiện, người chịu trách nhiệm và điều kiện chuyển trạng thái.

Không cho phép chuyển trực tiếp `HOAN_TAT` về `CHUA_BAT_DAU` để “làm lại cho tiện”. Nếu ghi nhận hoàn tất sai, phải có nghiệp vụ sửa sai hoặc đảo sự kiện được phê duyệt, giữ lịch sử. Nếu cần một lần thực hiện mới, tạo lần mới có liên kết với lần trước theo quy tắc đã thống nhất.

### 3.2. Lịch, kết quả và tài chính không nằm chung một trạng thái

| Trục | Ví dụ thông tin cần có | Một suy luận sai cần ngăn |
|---|---|---|
| Đặt lịch | Chưa đặt, đã giữ chỗ, đã xác nhận, đã hủy lịch, không đến | “Hủy lịch” nghĩa là “hủy dịch vụ” |
| Thực hiện | Chưa bắt đầu, đang thực hiện, tạm dừng, hoàn tất, đã hủy | “Thu đủ tiền” nghĩa là “đã làm xong” |
| Kết quả | Không áp dụng, chưa có, bản nháp, chờ duyệt, đã phát hành; số phiên bản | “Hoàn tất thực hiện” nghĩa là “người bệnh đã nhận kết quả” |
| Tài chính | Nghĩa vụ từng bên, số đã thu, công nợ, điều chỉnh, hoàn đang chờ và hoàn đã xác nhận | “Gói đóng” nghĩa là “không còn tiền phải hoàn” |

Với thành phần không có kết quả dạng báo cáo, đánh dấu `KHONG_AP_DUNG`, không để nó chờ kết quả vô thời hạn. Với thành phần có kết quả, có thể đã hoàn tất thực hiện nhưng kết quả còn chờ duyệt. Việc người bệnh đã được gửi hoặc đã xem kết quả là một sự kiện giao nhận riêng, nếu cơ sở cần theo dõi.

### 3.3. Giữ chỗ và tiếp nhận

Tạo gói không đồng nghĩa với đã đặt lịch cho mọi thành phần. Xác nhận một lịch cũng không đồng nghĩa với đã tiếp nhận người bệnh.

Khi thành phần cần lịch, yêu cầu giữ chỗ phải kiểm tra sức chứa, trạng thái nguồn lực, khoảng thời gian, giao nhau giữa các lịch và ràng buộc người bệnh mà cơ sở đã chọn áp dụng. Kiểm tra và ghi giữ chỗ phải là một thao tác được bảo vệ khỏi hai yêu cầu đồng thời cùng chiếm chỗ cuối.

Lịch bị hủy chỉ giải phóng chỗ. Chỉ định có thể vẫn chờ đặt lại nếu chưa có quyết định hủy dịch vụ. Không đến hẹn cũng không tự biến thành “đã sử dụng một lần” hoặc tự phát sinh khoản hoàn.

### 3.4. Sơ đồ điều phối một thành phần

```mermaid
flowchart TD
    A["Xác nhận gói và chốt phiên bản"] --> B["Sinh thành phần và chỉ định riêng"]
    B --> C["Đặt lịch theo sức chứa nếu cần"]
    C --> D["Tiếp nhận đúng lượt phục vụ"]
    D --> E["Bắt đầu và hoàn tất thành phần"]
    E --> F["Duyệt và phát hành đầu ra nếu áp dụng"]
    B --> G["Nhận đề nghị hủy thành phần"]
    G --> H{"Có quyền duyệt và vẫn chưa bắt đầu?"}
    H -->|Có| I["Ghi hủy và giải phóng giữ chỗ liên quan"]
    H -->|Không| J["Từ chối luồng hủy thường hoặc chuyển ngoại lệ"]
    I --> K["Điều chỉnh nghĩa vụ và lập khoản phải hoàn"]
    K --> L["Xác nhận hoàn thành công hoặc giữ hàng đợi lỗi"]
    F --> M["Tổng hợp tiến độ, đầu ra và tài chính riêng"]
    L --> M
    J --> M
```

Đây là luồng vận hành giả lập, không quy định trình tự chuyên môn. Kiểm tra ở nút H và ghi hủy ở nút I phải bảo vệ cùng phiên bản trạng thái; nếu thành phần đã bắt đầu trong lúc chờ duyệt, không tiếp tục áp dụng nhánh “chưa bắt đầu”. Một thành phần không cần đặt lịch hoặc không có báo cáo riêng được bỏ qua bước tương ứng theo cấu hình, không bị coi là thiếu dữ liệu.

## 4. Tổng hợp lên gói mà không che mất phần còn thiếu

Gói nên hiển thị ít nhất ba thông tin tách biệt: **tiến độ thực hiện**, **tình trạng đầu ra/kết quả**, **đối chiếu tài chính**. Có thể có thêm trạng thái hành chính như nháp, đã xác nhận, đã đóng.

Một quy tắc tổng hợp thực hiện cho bài tập này:

| Tiến độ gói | Điều kiện |
|---|---|
| `CHUA_BAT_DAU` | Còn thành phần chờ thực hiện và chưa thành phần nào từng bắt đầu hoặc hoàn tất |
| `DANG_THUC_HIEN` | Có thành phần đã bắt đầu/hoàn tất nhưng vẫn còn thành phần chưa kết thúc, kể cả đang tạm dừng |
| `KET_THUC_DU` | Toàn bộ nghĩa vụ bắt buộc đã được đáp ứng bằng các lần thực hiện hợp lệ |
| `KET_THUC_THIEU` | Không còn công việc mở, có phần đã hoàn tất nhưng ít nhất một nghĩa vụ bắt buộc bị hủy mà không được thay thế hợp lệ |
| `DA_HUY_TOAN_BO` | Tất cả thành phần đã hủy và không có thành phần hoàn tất |

Một gói chỉ gồm một thành phần đang làm vẫn thuộc `DANG_THUC_HIEN`. Một gói có hai thành phần hoàn tất và một thành phần còn chờ không được chuyển sang trạng thái kết thúc chỉ vì đã thu đủ tiền.

“Không còn việc mở” khác “đã đáp ứng đủ phạm vi”. Nếu cả ba thành phần bắt buộc đều có trạng thái kết thúc, nhưng một thành phần là `DA_HUY`, gói kết thúc thiếu chứ không hoàn tất đủ. Không được bỏ dòng đã hủy ra khỏi mẫu số rồi trình bày thành “100% đã thực hiện”. Nên hiển thị: “2/3 thành phần đã hoàn tất, 1 thành phần đã hủy”.

Nếu có thay thế được phê duyệt, liên kết thành phần thay thế với đúng nghĩa vụ ban đầu và quy định nghĩa vụ đó được đáp ứng bằng gì. Không đếm cả thành phần cũ và mới thành hai lần sử dụng. Dòng tùy chọn chưa được chọn không phải một nghĩa vụ đã xác nhận nên không tự đưa vào mẫu số.

Gói hết hạn sử dụng nhưng còn công việc chưa xử lý cần một hàng đợi xử lý hết hạn. Không tự đánh dấu các thành phần còn lại là hoàn tất. Nếu cơ sở quyết định đóng hoặc hủy chúng, phải ghi sự kiện và giải quyết riêng ảnh hưởng tài chính.

## 5. Giá gói, giá thành phần và phần từng bên chịu

### 5.1. Một giá bán tổng vẫn cần phân bổ rõ

Gói giá cố định không bắt buộc phải thu tiền từng thành phần vào từng thời điểm. Tuy nhiên, muốn hủy một phần, đối chiếu bên chi trả hoặc phân tích sử dụng, cần có phương pháp phân bổ được chốt và kiểm tra được.

Những mô hình thường phải phân biệt trong yêu cầu:

- **Giá gói cố định, phân bổ cố định:** mỗi thành phần có giá trị phân bổ; hủy một phần xử lý theo chính sách đã thỏa thuận.
- **Giá từ tổng thành phần sau giảm giá:** giá thay đổi theo thành phần thực sự được chọn và điều kiện giảm giá.
- **Giá gói có tái tính khi thay đổi phạm vi:** hủy một phần có thể làm mất ưu đãi theo quy tắc công khai, đã được xác nhận.

Không trộn các mô hình trong cùng một phép tính. Bài tập này dùng mô hình thứ nhất, **không truy thu lại ưu đãi khi hủy một thành phần chưa bắt đầu**. Đây là giả định của bài, không phải một chính sách mặc định cho cơ sở y tế.

Nếu dùng phân bổ theo tỷ lệ, phải chốt đơn vị làm tròn và quy tắc phân bổ phần dư. Sau làm tròn, tổng các dòng vẫn phải đúng bằng giá gói; không đẩy chênh lệch không giải thích được sang phần người bệnh chịu.

### 5.2. Nghĩa vụ thanh toán khác dòng tiền

Với mỗi thành phần, tách:

1. Giá trị phải thanh toán còn hiệu lực sau các điều chỉnh đã duyệt.
2. Phần người bệnh chịu, phần bảo hiểm chịu, phần bên khác chịu nếu có.
3. Tiền thực tế đã nhận từ từng bên và các khoản được phân bổ vào thành phần.
4. Phần còn phải thu, phần thừa cần xử lý và các lệnh hoàn đang chờ hoặc đã xác nhận.

Trong phạm vi bài không có thuế hay phụ phí:

```text
Giá trị phải thanh toán của thành phần
  = Phần người bệnh chịu + Phần bảo hiểm chịu + Phần bên khác chịu

Giá gói đã chốt ban đầu
  = Tổng giá trị phân bổ ban đầu của các thành phần

Giá trị phải thanh toán hiện tại của gói
  = Tổng giá trị còn hiệu lực của các thành phần sau điều chỉnh được duyệt

Tiền đã thu ròng từ một bên
  = Tiền đã nhận từ bên đó - Tiền đã hoàn thành công cho bên đó
```

Khoản bảo hiểm dự kiến chấp nhận không phải tiền đã thu. Giảm khoản phải thu bảo hiểm chưa được thanh toán là điều chỉnh công nợ, không phải hoàn tiền cho bảo hiểm.

Khi một bên có tiền thừa cần hoàn và bên khác còn công nợ, không được lấy tổng ròng toàn gói để che hai việc này. Theo dõi theo từng bên và từng nguồn tiền. Tiền thừa cũng không mặc nhiên là “công nợ âm đã được hoàn”.

### 5.3. Trạng thái quyền lợi và người chịu tiền

Cần nhận diện riêng phần đang ước tính, chờ xác nhận, đã xác nhận hoặc bị từ chối theo quy trình đối chiếu của cơ sở. Không biến con số dự kiến thành cam kết quyền lợi chắc chắn với người bệnh.

Nếu số bảo hiểm chịu thay đổi, lưu căn cứ, thời điểm và quyết định điều chỉnh trách nhiệm. Không tự chuyển mọi khoản bị từ chối sang người bệnh chỉ để làm sổ đối chiếu cân. Cần xác định bên thực sự chịu khoản đó theo thỏa thuận và phê duyệt áp dụng cho giao dịch; thông tin cho người bệnh theo quy trình đã được thống nhất.

## 6. Sản phẩm mẫu: một gói, ba thành phần

### 6.1. Quy tắc của tình huống

Cơ sở giả lập sử dụng danh mục `G-01/v3`, tên “Gói dịch vụ tổng hợp A”. Ngày `D` là ngày mở gói, không phải một ngày lịch thực tế. Mọi số tiền bên dưới tính bằng VND.

- Một gói gồm đúng ba thành phần bắt buộc, mỗi thành phần một lần.
- Được thực hiện qua nhiều lượt phục vụ, trong thời hạn 30 ngày kể từ ngày mở.
- Xác nhận gói chốt giá 900.000 và bảng phân bổ dưới đây.
- Thành phần chưa bắt đầu được hủy sau khi người có quyền duyệt. Không tính phí hủy và không tái tính ưu đãi.
- Thành phần đã bắt đầu phải được xử lý ngoại lệ, không áp dụng tự động quy tắc hoàn toàn bộ dành cho thành phần chưa bắt đầu.
- Phần bảo hiểm trong bảng được coi là đã xác nhận cho mục đích bài tập, nhưng **chưa nhận được tiền từ bảo hiểm**.
- Dịch vụ K không có báo cáo kết quả riêng; dịch vụ X và H có đầu ra quản lý theo phiên bản.

| Thành phần | Chỉ định | Dịch vụ giả lập | Giá bán lẻ tham khảo | Phân bổ giá gói | Người bệnh chịu | Bảo hiểm chịu |
|---|---|---|---:|---:|---:|---:|
| `TP-01` | `CD-901` | Dịch vụ K | 300.000 | 250.000 | 150.000 | 100.000 |
| `TP-02` | `CD-902` | Dịch vụ X | 450.000 | 350.000 | 200.000 | 150.000 |
| `TP-03` | `CD-903` | Dịch vụ H | 350.000 | 300.000 | 250.000 | 50.000 |
| **Tổng** | | | **1.100.000** | **900.000** | **600.000** | **300.000** |

Tên K, X và H chỉ giúp phân biệt dịch vụ trong bài. Không dùng chúng để suy luận nhu cầu chuyên môn hoặc thứ tự điều trị. Giá bán lẻ tham khảo không được dùng thay cho cột phân bổ khi tính hoàn trong tình huống này.

### 6.2. Nhận diện và lịch sử ban đầu

- Hồ sơ người bệnh: `BN-101`.
- Gói giao dịch: `GDG-801`, tham chiếu bản chụp `G-01/v3`.
- Lịch hẹn `LH-501` ngày D dự kiến phục vụ K và X; sau tiếp nhận, hai thành phần được liên kết với lượt `LK-701`.
- Lịch `LH-502` ngày D+2 dự kiến phục vụ H. Chưa có lượt tiếp nhận thực tế cho lần này.
- Phiếu thu `PT-601` xác nhận đã nhận 600.000 từ người bệnh. Chi tiết phân bổ: K 150.000, X 200.000, H 250.000.
- Khoản 300.000 bảo hiểm chịu đang là khoản phải thu được theo dõi theo ba thành phần. Không có phiếu thu bảo hiểm.

Một lịch có thể chứa nhiều thành phần, nhưng mỗi thành phần vẫn phải có liên kết lịch riêng và kiểm tra nguồn lực tương ứng. Mã lịch không thay thế mã chỉ định.

### 6.3. Diễn tiến thực hiện độc lập

| Mốc | K | X | H | Tiến độ gói | Đầu ra đáng chú ý |
|---|---|---|---|---|---|
| Sau xác nhận, trước phục vụ | Chưa bắt đầu | Chưa bắt đầu | Chưa bắt đầu | `CHUA_BAT_DAU` | Chưa có đầu ra X, H |
| K hoàn tất, X bắt đầu | Hoàn tất | Đang thực hiện | Chưa bắt đầu | `DANG_THUC_HIEN` | K không áp dụng báo cáo riêng |
| X hoàn tất, đang duyệt kết quả | Hoàn tất | Hoàn tất | Chưa bắt đầu | `DANG_THUC_HIEN` | X có bản chờ duyệt, chưa được coi là đã phát hành |
| H được duyệt hủy trước khi bắt đầu | Hoàn tất | Hoàn tất | Đã hủy | `KET_THUC_THIEU` | X vẫn quản lý theo tiến trình kết quả riêng |
| Kết quả X phiên bản 1 được phát hành | Hoàn tất | Hoàn tất | Đã hủy | `KET_THUC_THIEU` | Có thể cung cấp đầu ra X; H không có kết quả vì đã hủy |

Việc phát hành X không cần đợi H được thực hiện vì tình huống không đặt điều kiện phụ thuộc đó. Nếu cơ sở có điều kiện phát hành khác, phải biểu diễn và phê duyệt rõ, không suy ra từ việc hai dịch vụ cùng thuộc một gói.

### 6.4. Sản phẩm đầu ra: bộ tiêu chí nghiệm thu đầu-cuối

Bảng dưới là đặc tả có thể giao cho đội triển khai và kiểm thử. Ca chính đi từ xác nhận `GDG-801`, thu tiền, phục vụ K/X, hủy H, phát hành X đến hoàn tiền; các bước hủy/hoàn được tính chi tiết tại mục 7. Không giả định đã thu đủ bảo hiểm ở bất kỳ bước nào.

| Mã | Given — Điều kiện đầu vào | When — Sự kiện | Then — Đầu ra kiểm chứng được |
|---|---|---|---|
| `AC-01` | `BN-101` hợp lệ; `G-01/v3` được phép mở | Xác nhận với một mã yêu cầu, sau đó gửi lại cùng mã | Một `GDG-801`, ba thành phần `TP-01`, `TP-02`, `TP-03` và ba chỉ định `CD-901`, `CD-902`, `CD-903`; chốt giá 900.000, người bệnh 600.000, bảo hiểm 300.000; trả lại giao dịch cũ khi gửi lặp |
| `AC-02` | Gói đã xác nhận, chưa thu tiền | Xác nhận `PT-601` nhận 600.000 từ người bệnh | Phân bổ K/X/H lần lượt 150.000/200.000/250.000; tổng tiền nhận là 600.000, không cộng thêm dòng cha; bảo hiểm đã nhận bằng 0 |
| `AC-03` | K/X có `LH-501`, H có `LH-502` | Tiếp nhận `LK-701`, hoàn tất K và X | Chỉ K/X gắn lượt thực tế này; H chưa có lượt thực tế và vẫn chưa bắt đầu; gói đang thực hiện, X có thể còn chờ duyệt đầu ra |
| `AC-04` | K/X hoàn tất, H chưa bắt đầu; người duyệt đủ quyền | Duyệt hủy `TP-03/CD-903` | H `DA_HUY`, giải phóng phần giữ chỗ của H; gói `KET_THUC_THIEU`; lưu quyết định và liên kết điều chỉnh, không xóa thành phần |
| `AC-05` | H đã hủy hợp lệ, tiền ban đầu theo `PT-601` | Ghi điều chỉnh nghĩa vụ | Giá trị hiện tại 600.000; người bệnh chịu 350.000, bảo hiểm chịu 250.000; phải hoàn người bệnh 250.000, giảm công nợ bảo hiểm 50.000, không chuyển tiền hoàn bảo hiểm |
| `AC-06` | X hoàn tất, bản kết quả v1 đang chờ duyệt | Người được phân công duyệt và phát hành v1 | Kết quả liên kết `CD-902`, có người/thời điểm phát hành; không đổi trạng thái hủy H hay tạo thêm khoản thu; chỉ người nhận được phép mới nhận đầu ra |
| `AC-07` | Lệnh `HT-701` đang xử lý, giữ hạn mức hoàn 250.000 | Nhận xác nhận hoàn thành công và thông báo lặp | Chỉ ghi hoàn thành công một lần 250.000 theo nguồn `PT-601`; thu ròng người bệnh 350.000, phải hoàn còn 0; công nợ bảo hiểm vẫn 250.000 |
| `AC-08` | H đã bắt đầu trước khi quyết định hủy được ghi | Gửi quyết định dựa trên trạng thái cũ | Chặn nhánh hủy chưa bắt đầu, đưa sang xử lý ngoại lệ có người phụ trách; không tự đặt nghĩa vụ về 0 hoặc tự tạo lệnh hoàn |

Đầu ra cuối ca chính phải hiển thị đồng thời: **K/X hoàn tất, H đã hủy; X v1 đã phát hành; người bệnh đã trả ròng 350.000; bảo hiểm còn phải thu 250.000**. Vì vậy, có thể kết thúc việc thực hiện nhưng chưa kết thúc đối chiếu tài chính toàn gói.

### 6.5. Vì sao chọn thiết kế này?

1. **Chốt phiên bản thay vì đọc giá danh mục hiện tại:** giữ nguyên thỏa thuận 900.000 ngay cả khi ngừng bán v3; nếu không, khoản hoàn hôm nay có thể khác khoản đã chốt hôm qua.
2. **Một nghĩa vụ, một đơn vị sử dụng có nhận diện riêng:** cho phép K/X kết thúc trong `LK-701` còn H chờ lượt khác; tránh đánh dấu cả gói hoàn tất hoặc nhân đôi lượt dùng chỉ vì gửi lại yêu cầu.
3. **Tách nghĩa vụ và dòng tiền theo từng bên:** H làm giảm giá trị 300.000 nhưng chỉ hoàn người bệnh 250.000 vì bảo hiểm chưa trả 50.000; cách tách này ngăn trả nhầm nguồn tiền.
4. **Kết thúc thực hiện không đóng mọi hàng đợi:** kết quả X và xác nhận hoàn vẫn có chủ thể, quyền và bằng chứng riêng; lỗi hoàn phải còn hiển thị để xử lý tiếp.

Nhánh ngoại lệ `AC-08` không quy định kết quả tài chính cuối cùng cho thành phần đã bắt đầu vì bài không có chính sách đó. Sản phẩm cần ghi trạng thái chờ quyết định, lý do và người có quyền xử lý; không tự bổ sung mức phí hoặc hướng dẫn chuyên môn để lấp chỗ thiếu.

## 7. Hủy một thành phần đã thu tiền: xử lý cả công việc và tiền

### 7.1. Các bước kiểm soát

Khi đề nghị hủy H trong `GDG-801`:

1. Xác định đúng `TP-03/CD-903`, không chỉ tìm theo tên dịch vụ H.
2. Kiểm tra trạng thái hiện tại, lịch, bằng chứng đã bắt đầu, giao dịch tài chính và các lần điều chỉnh trước.
3. Khóa hoặc kiểm tra phiên bản dữ liệu để một yêu cầu bắt đầu thực hiện và một yêu cầu hủy không cùng được chấp nhận trái nhau.
4. Ghi đề nghị, lý do, người đề nghị, người duyệt và quyết định. Trong bộ dữ liệu này H vẫn chưa bắt đầu nên đủ điều kiện hủy theo giả định đã nêu.
5. Ghi `DA_HUY` cho H và giải phóng lịch `LH-502`. Nếu lịch có việc khác ngoài H, chỉ bỏ giữ chỗ của H; không xóa cả lịch một cách máy móc.
6. Tạo điều chỉnh giá trị phải thanh toán của H về 0, giữ nguyên phân bổ gốc để truy vết.
7. Lập khoản phải hoàn 250.000 cho người bệnh và giảm khoản phải thu bảo hiểm 50.000. Liên kết các dòng này với đúng H và phiếu thu/phân bổ gốc.
8. Thực hiện hoàn theo quyền hạn và ghi xác nhận thành công hoặc thất bại. Gửi yêu cầu hoàn không phải là đã hoàn tiền.
9. Tổng hợp lại gói và đưa các việc còn chờ vào hàng đợi: hoàn chưa xong, kết quả X chưa phát hành hoặc chứng từ điều chỉnh chưa hoàn tất.

Nếu phần thực hiện và phần tài chính nằm ở hai hệ thống, cần mã tương quan chung và cơ chế thử lại không nhân đôi giao dịch. Khi một bước lỗi, hiển thị trạng thái chờ xử lý, không thông báo “đã hủy và hoàn tiền xong” chỉ vì bên thực hiện đã ghi hủy.

### 7.2. Số tiền đúng trước và sau hủy

| Chỉ tiêu | Ban đầu | Sau duyệt hủy, chưa hoàn thành công | Sau hoàn thành công |
|---|---:|---:|---:|
| Giá trị phải thanh toán hiện tại của gói | 900.000 | 600.000 | 600.000 |
| Phần người bệnh chịu | 600.000 | 350.000 | 350.000 |
| Phần bảo hiểm chịu, còn phải thu | 300.000 | 250.000 | 250.000 |
| Tiền đã nhận từ người bệnh | 600.000 | 600.000 | 600.000 |
| Tiền đã hoàn thành công cho người bệnh | 0 | 0 | 250.000 |
| Tiền thu ròng từ người bệnh | 600.000 | 600.000 | 350.000 |
| Còn phải hoàn cho người bệnh | 0 | 250.000 | 0 |

Sau khi hoàn xong: `350.000 + 250.000 = 600.000`. Trong đó 350.000 là tiền người bệnh đã trả ròng; 250.000 là nghĩa vụ bảo hiểm chưa thu, không phải tiền đã nằm trong quỹ.

Không hoàn 300.000 cho người bệnh vì đó là toàn bộ giá trị phân bổ của H, bao gồm 50.000 thuộc trách nhiệm bảo hiểm. Cũng không hoàn 350.000 theo giá bán lẻ H. Bảo hiểm chưa trả nên không có khoản chuyển tiền hoàn bảo hiểm trong ca này.

Nếu ca khác đã nhận tiền bảo hiểm, phải đối chiếu chính nguồn tiền đó và áp dụng quy trình hoàn/bù trừ được duyệt. Không dùng kết quả của ca “chưa thu bảo hiểm” cho ca “đã thu bảo hiểm”.

### 7.3. Không lặp hoàn khi thao tác lặp

Ví dụ lệnh hoàn `HT-701` có mã yêu cầu duy nhất `HUY-TP03-01`. Khi màn hình gửi lại do mất kết nối, hệ thống tra yêu cầu cũ và trả trạng thái hiện có, không tạo thêm 250.000 hoàn lần hai. Khi ngân hàng hoặc cổng thanh toán gửi lại cùng thông báo, cũng chỉ ghi một lần xác nhận.

Giới hạn đối chiếu phải dựa trên số thực thu còn có thể hoàn, các khoản hoàn đã xác nhận và những khoản đang giữ cho lệnh hoàn chưa kết thúc. Không chỉ kiểm tra “đã hoàn thành công bằng 0”, vì có thể đã tồn tại một lệnh đang xử lý 250.000.

## 8. Hai thay đổi không được làm mất dấu gói

### 8.1. Điều chỉnh kết quả đã phát hành

Giả sử kết quả X của `CD-902` đã phát hành ở phiên bản 1, sau đó cần chỉnh một thông tin hành chính. Chỉ mô tả quy trình quản lý phiên bản, không diễn giải nội dung chuyên môn:

- Người có quyền tạo đề nghị sửa, ghi lý do và phần thay đổi.
- Tạo phiên bản 2 liên kết với phiên bản 1; bản cũ giữ nguyên, không ghi đè nội dung đã phát hành.
- Phiên bản 2 đi qua bước duyệt và phát hành theo phân quyền. Bản nháp mới không tự thay bản chính thức đang có hiệu lực.
- Sau phát hành, xác định phiên bản hiện hành là 2, bản 1 là bản đã được thay thế. Người có quyền vẫn tra được lịch sử và thời điểm mỗi bản từng có hiệu lực.
- Ghi nhận việc thông báo/cấp lại cho những người nhận được phép, tránh gửi nhầm sang người không còn quyền truy cập.

`CD-902` vẫn là chỉ định của X trong `GDG-801`, không tự sinh một dịch vụ mới và không thu tiền lần hai chỉ vì có thêm phiên bản kết quả. Thực hiện vẫn `HOAN_TAT`; tài chính chỉ thay đổi nếu có một nghiệp vụ điều chỉnh tài chính riêng, được phê duyệt và có lý do.

### 8.2. Gộp hồ sơ người bệnh trùng

Giả sử phát hiện hồ sơ `BN-102` là bản trùng của `BN-101`. Một lịch chờ của người bệnh đang nằm ở `BN-102`. Việc gộp phải qua xác minh và phê duyệt theo quyền của cơ sở, không dựa chỉ vào trùng tên.

Sau gộp, cần kiểm chứng:

- Có hồ sơ đích rõ ràng và bảng liên kết nhận diện cũ sang nhận diện đích; biết giao dịch ban đầu được tạo ở hồ sơ nào.
- Gói, lịch, lượt phục vụ, chỉ định và kết quả được tìm đúng dưới người bệnh hợp nhất mà không xóa lịch sử nguồn.
- Chứng từ thu, hoàn và phần bảo hiểm vẫn liên kết đúng giao dịch và bên chi trả; không chuyển trách nhiệm thanh toán chỉ vì đổi hồ sơ tra cứu.
- Không gộp hai gói đã mua thành một gói chỉ vì chúng cùng mã danh mục.
- Không xóa một chỉ định đã thực hiện do nó giống tên với chỉ định khác. Trường hợp nghi đặt lặp phải được xử lý như một quyết định riêng.
- Quyền truy cập được kiểm tra lại trên hồ sơ sau gộp; gộp nhận diện không phải cấp thêm quyền xem kết quả.

Nếu sau gộp lộ ra hai lịch trùng nguồn lực hoặc trùng thời gian của người bệnh, đưa vào xử lý xung đột. Không tự coi gộp hồ sơ là đã giải quyết xong các lịch này.

## 9. Mô hình dữ liệu và các bất biến nghiệp vụ

### 9.1. Những liên kết tối thiểu

| Đối tượng | Dữ liệu/liên kết chủ chốt |
|---|---|
| Phiên bản gói danh mục | Mã gói, phiên bản, hiệu lực bán, cấu hình thành phần, quy tắc giá và sử dụng |
| Gói giao dịch | Mã giao dịch, người bệnh, bản chụp phiên bản, thời điểm xác nhận, thời hạn, trạng thái hành chính |
| Thành phần giao dịch | Mã thành phần, gói cha, dịch vụ, lần sử dụng, nghĩa vụ bắt buộc, giá phân bổ gốc, phiên bản dữ liệu |
| Chỉ định | Mã chỉ định, thành phần, đơn vị phụ trách, trạng thái thực hiện, lượt phục vụ thực tế nếu đã có |
| Liên kết lịch | Mã chỉ định, mã lịch, nguồn lực và phần sức chứa giữ, trạng thái giữ chỗ |
| Kết quả và phiên bản | Mã chỉ định, mã kết quả, số phiên bản, bản được thay thế, trạng thái duyệt/phát hành, người thực hiện sự kiện |
| Phân bổ trách nhiệm | Thành phần, bên chịu tiền, số tiền, mức xác nhận, căn cứ và các lần điều chỉnh |
| Phân bổ thu/hoàn | Chứng từ, bên trả/nhận, nguồn thu gốc, thành phần, số tiền, trạng thái, mã chống lặp |
| Sự kiện kiểm toán | Đối tượng, hành động, trước/sau, người thực hiện/phê duyệt, thời điểm, lý do, mã yêu cầu liên quan |

Không bắt buộc những đối tượng này phải là từng bảng vật lý riêng. Nhưng hệ thống phải giữ được các quan hệ và trả lời được lịch sử nghiệp vụ tương ứng.

### 9.2. Bất biến để nghiệm thu

1. Một lần thực hiện chỉ được tính cho đúng một nghĩa vụ của gói, trừ khi có mô hình chia sẻ được đặc tả riêng; không mặc định dùng một lần để hoàn tất hai gói.
2. Mỗi thành phần xác nhận có giá phân bổ và trách nhiệm từng bên cân bằng; tổng phân bổ gốc bằng giá gói đã chốt.
3. Dòng thu ở cấp gói và dòng phân bổ xuống thành phần không phải hai khoản thu khác nhau. Báo cáo không được cộng cả cha lẫn con.
4. `DA_HUY` và `HOAN_TAT` là hai kết quả khác nhau. Không xóa thành phần hủy khỏi lịch sử sử dụng.
5. Lịch chỉ được giữ trong sức chứa đã cho phép. Gửi hai yêu cầu đồng thời không tạo thêm sức chứa.
6. Kết quả phát hành gắn với một chỉ định xác định; sửa kết quả giữ phiên bản cũ và không làm mất liên kết gói.
7. Tiền hoàn thành công không vượt nguồn tiền đã nhận còn có thể hoàn; không hoàn phần một bên khác chưa trả.
8. Thay đổi danh mục không tự sửa giao dịch đã chốt; điều chỉnh giao dịch phải có sự kiện riêng.
9. Gộp hồ sơ không làm tăng số thành phần đã dùng, không nhân đôi tiền thu và không làm mất dấu người bệnh nguồn.
10. Tất cả thao tác lặp như xác nhận gói, hủy thành phần và ghi nhận hoàn phải có cách phát hiện trùng yêu cầu. Khóa chống lặp có phạm vi gắn với giao dịch/nghiệp vụ, không phải chỉ với tên dịch vụ.

## 10. Phân quyền và trách nhiệm xử lý

| Vai trò giả lập | Được thực hiện | Giới hạn cần kiểm soát |
|---|---|---|
| Tiếp nhận/đặt lịch | Tra cứu người bệnh trong phạm vi được giao, mở gói theo danh mục được phép, đặt và đổi lịch | Không sửa kết quả đã phát hành, không tự hoàn tiền hoặc gộp hồ sơ |
| Đơn vị thực hiện | Xem chỉ định được giao, cập nhật tiến độ, tạo đầu ra trong phạm vi nhiệm vụ | Không sửa giá gói, không đánh dấu hoàn tất thành phần của đơn vị khác |
| Người duyệt/phát hành kết quả | Duyệt và phát hành phiên bản được phân công, phê duyệt điều chỉnh theo quy trình | Không dùng quyền này để đổi nghĩa vụ tài chính |
| Thu ngân | Thu, phân bổ và thực hiện khoản hoàn đã được duyệt theo hạn mức | Không cần xem toàn bộ nội dung kết quả để hoàn tiền; không tự sửa trạng thái thực hiện |
| Đối chiếu bảo hiểm | Quản lý phần chi trả và hồ sơ chứng minh cần thiết trong phạm vi được cấp | Không mặc định xem mọi hồ sơ/kết quả của người bệnh |
| Người duyệt hủy/điều chỉnh | Duyệt theo loại nghiệp vụ, hạn mức và đơn vị được giao | Không dùng một phê duyệt chung để bỏ qua kiểm tra thực hiện và tiền |
| Người quản trị dữ liệu người bệnh | Xác minh, gộp và xử lý nhận diện theo quy trình | Không tự xóa giao dịch nghi trùng hoặc thay người chịu tiền |

Phân quyền cần xét cả hành động lẫn phạm vi: cơ sở, đơn vị, nhiệm vụ được giao, đối tượng và dữ liệu cần thấy. Một gói đi qua nhiều đơn vị không có nghĩa mọi đơn vị được xem mọi kết quả trong gói.

Nhật ký phải giúp xác định ai đã làm gì, khi nào, vì sao và dựa trên phê duyệt nào. Hạn chế đưa nội dung nhạy cảm không cần thiết vào nhật ký kỹ thuật, báo cáo tài chính hoặc thông báo hoàn tiền. Nếu điều chỉnh hay phát hành tạo thông báo ra bên ngoài, chỉ gửi đến người nhận đã được phép, với nội dung tối thiểu cần thiết.

## 11. Đối chiếu vận hành và tài chính

### 11.1. Một màn hình gói nên cho thấy gì?

Phần tổng quan có mã gói giao dịch, người bệnh, phiên bản đã chốt, thời hạn, tiến độ và cảnh báo. Bảng thành phần hiển thị mã chỉ định, đơn vị, lịch/lượt thực tế, trạng thái thực hiện, kết quả hiện hành và phần tiền liên quan. Không chỉ có một nhãn “đã xong”.

Phần tài chính nên đặt cạnh nhau:

- Giá gốc và những điều chỉnh đã duyệt.
- Nghĩa vụ hiện tại của từng bên.
- Tiền đã nhận và đã hoàn thành công của từng bên.
- Khoản còn phải thu, khoản còn phải hoàn và lệnh đang xử lý.
- Liên kết chứng từ gốc và các sự kiện điều chỉnh để tra soát.

### 11.2. Những báo cáo không được đánh đồng

| Nhu cầu | Đơn vị đo phù hợp | Bẫy thường gặp |
|---|---|---|
| Theo dõi gói đã mở | Số gói giao dịch | Đếm ba thành phần thành ba gói |
| Theo dõi sử dụng dịch vụ | Số đơn vị thành phần hoàn tất | Tính gói đã thu tiền thành đã sử dụng hết |
| Theo dõi tồn việc | Thành phần chưa kết thúc, theo đơn vị và thời hạn | Loại hết gói kết thúc thiếu mà quên khoản hoàn còn chờ |
| Theo dõi đầu ra | Kết quả chờ duyệt/chờ phát hành, theo chỉ định | Đếm phiên bản điều chỉnh thành một dịch vụ mới |
| Đối chiếu thu và hoàn | Giao dịch tiền đã xác nhận, theo nguồn/bên | Cộng khoản bảo hiểm phải thu vào tiền mặt đã thu |
| Kiểm tra giá trị dịch vụ | Giá trị còn hiệu lực và điều chỉnh, theo thành phần | Cộng giá bán gói với toàn bộ phân bổ thành phần |

Giá trị phân bổ phục vụ quản lý trong bài không tự xác định thời điểm ghi nhận doanh thu kế toán. Nếu dự án cần báo cáo kế toán, phải đặc tả riêng căn cứ, thời điểm, phương pháp và đối chiếu với bộ phận chịu trách nhiệm; không suy ra từ nhãn `HOAN_TAT`.

### 11.3. Hàng đợi sai lệch cần xử lý

Các sai lệch hữu ích để phát hiện: thành phần đã hủy nhưng còn lịch giữ chỗ; có khoản phải hoàn mà chưa có lệnh; lệnh hoàn thất bại nhưng màn hình gói hiển thị đã hoàn; đã nhận bảo hiểm nhưng vẫn ghi đủ công nợ; thành phần hoàn tất có yêu cầu đầu ra nhưng chưa có kết quả; gói hết hạn còn việc mở; phân bổ tổng không bằng giá gói.

Mỗi sai lệch cần có người phụ trách, thời điểm phát hiện, bằng chứng, hạn xử lý nội bộ và kết quả xử lý. Không sửa trực tiếp số tổng để che sai lệch ở dòng chi tiết.

## 12. Kịch bản kiểm chứng với dữ liệu giả lập

Các ca dưới đây độc lập khi có ghi “khôi phục dữ liệu ban đầu”. Không cộng dồn tiền hoặc trạng thái giữa các ca độc lập.

| Mã ca | Dữ kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| `KT-01` | Xác nhận `GDG-801` từ `G-01/v3`, gửi lại cùng mã yêu cầu | Chỉ một gói và ba thành phần; không sinh thêm bộ chỉ định/phiếu thu |
| `KT-02` | Khôi phục ban đầu; hoàn tất K, bắt đầu X, chưa làm H | Gói đang thực hiện; không thay đổi phần tiền hoặc trạng thái H |
| `KT-03` | Nguồn lực `NL-01` sức chứa một, khung 09:00–09:30 ngày D+2; hai yêu cầu đặt cùng khung cho `CD-903` và chỉ định giả lập khác `CD-999` đến đồng thời | Tối đa một yêu cầu giữ chỗ thành công; yêu cầu còn lại nhận xung đột hoặc phải chọn chỗ khác; không có hai lịch hợp lệ chiếm cùng sức chứa |
| `KT-04` | Khôi phục ban đầu; hủy lịch H nhưng không có quyết định hủy dịch vụ | Giải phóng lịch; H vẫn chờ đặt lại, chưa có điều chỉnh tiền hoặc khoản hoàn |
| `KT-05` | K, X hoàn tất; H chưa bắt đầu, đã thu phần người bệnh như bảng; duyệt hủy H | H đã hủy, gói kết thúc thiếu; nghĩa vụ còn 600.000, người bệnh 350.000, bảo hiểm 250.000; khoản phải hoàn người bệnh 250.000 |
| `KT-06` | Sau `KT-05`, gửi lệnh hoàn hai lần cùng mã, nhận thông báo thành công lặp | Chỉ một lệnh có hiệu lực, tổng hoàn thành công 250.000, thu ròng người bệnh 350.000 |
| `KT-07` | Sau `KT-05`, lệnh hoàn thất bại và chưa có lần thành công | Tiền đã hoàn thành công vẫn 0, còn phải hoàn 250.000; gói không được báo tài chính đã xử lý xong |
| `KT-08` | Khôi phục ban đầu; một nhân viên bắt đầu H đồng thời người khác duyệt hủy H | Chỉ chuyển trạng thái phù hợp với phiên bản dữ liệu mới nhất; nếu bắt đầu trước, hủy theo luồng chưa bắt đầu bị chặn và chuyển xử lý ngoại lệ; nếu hủy trước, không cho bắt đầu |
| `KT-09` | X đã có kết quả phát hành v1, tạo bản sửa v2 chưa duyệt rồi phát hành theo đúng quyền | Khi v2 còn nháp, v1 vẫn là bản chính thức; sau phát hành v2 hiện hành, v1 còn lưu; không thêm thành phần, lần thu hoặc thay tiến độ thực hiện |
| `KT-10` | Gộp `BN-102` vào `BN-101` có phê duyệt; hồ sơ nguồn có một lịch và một giao dịch riêng | Tra cứu được các liên kết dưới hồ sơ đích, giữ nhận diện nguồn; không gộp giao dịch hoặc xóa chỉ định chỉ vì cùng tên |
| `KT-11` | Mở danh mục `v4` với giá khác sau khi `GDG-801` đã xác nhận | `GDG-801` giữ v3 và giá đã chốt; giao dịch mới dùng phiên bản được phép theo ngày hiệu lực |
| `KT-12` | Người dùng thu ngân thử sửa nội dung kết quả; người dùng đơn vị X thử xem toàn bộ kết quả ngoài phạm vi được giao | Từ chối hành động/truy cập trái quyền, giữ nhật ký phù hợp; vẫn cho phép tác vụ hợp lệ cần thiết cho vai trò |
| `KT-13` | Đến hết thời hạn sử dụng, H chưa làm và chưa có quyết định xử lý | Đưa H vào hàng đợi hết hạn; không tự đánh dấu hoàn tất hoặc coi tiền đã hoàn |

Ngoài kiểm thử đường đi thành công, phải kiểm tra trạng thái trung gian và cách phục hồi sau lỗi. Đặc biệt, mỗi ca hủy hoặc hoàn cần kiểm tra cả màn hình nghiệp vụ, sổ chi tiết, lịch giữ chỗ và nhật ký, không chỉ thông báo “thành công”.

## 13. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng “đã thu gói” để đánh dấu cả ba thành phần hoàn tất | Trộn trục tiền với thực hiện; H chưa làm bị mất khỏi tồn việc | Sai: thu `PT-601` → hoàn tất gói. Đúng: chỉ ghi nhận thu; tổng hợp thực hiện từ từng `CD` và nghĩa vụ đã xác nhận |
| Hủy `LH-502` rồi tự hủy H và hoàn tiền | Đồng nhất lịch với chỉ định; một lần đổi hẹn làm mất quyền sử dụng dịch vụ | Chỉ giải phóng giữ chỗ khi hủy lịch; H vẫn chờ đặt lại đến khi có quyết định hủy dịch vụ riêng |
| Hoàn người bệnh 300.000 hoặc 350.000 khi hủy H | Dùng toàn bộ phân bổ hoặc giá bán lẻ thay cho nguồn tiền người bệnh đã trả; hoàn sai bên và sai số | Đối chiếu `PT-601`: hoàn người bệnh 250.000, giảm khoản bảo hiểm chưa thu 50.000; giữ giá phân bổ gốc để truy vết |
| Trừ 250.000 khỏi thu ròng ngay khi gửi lệnh hoàn | Nhầm yêu cầu hoàn với tiền đã chuyển thành công; lệnh thất bại bị che mất | Giữ thu ròng 600.000 lúc đang xử lý; chỉ còn 350.000 sau xác nhận thành công; giữ khoản phải hoàn trong hàng đợi khi thất bại |
| Hai yêu cầu đều đọc “chưa bắt đầu” rồi một bên ghi bắt đầu, một bên ghi hủy | Kiểm tra và ghi trạng thái không bảo vệ cùng phiên bản; dịch vụ vừa được làm vừa được hoàn theo luồng thường | Đối chiếu phiên bản tại lúc ghi; bên thua xung đột phải đọc lại trạng thái và chuyển đúng luồng ngoại lệ, không tự thử lại quyết định cũ |
| Thay danh mục v3 bằng v4 làm giá `GDG-801` đổi theo | Gói giao dịch chỉ tham chiếu cấu hình sống; mất thỏa thuận và căn cứ hoàn | Lưu bản chụp phiên bản/giá; mọi chuyển đổi gói đang dùng cần điều chỉnh riêng có phê duyệt và ảnh hưởng trước/sau |
| Gộp hồ sơ làm xóa chỉ định giống tên hoặc cấp thêm quyền xem kết quả | Coi gộp nhận diện là gộp giao dịch/quyền; mất bằng chứng và lộ dữ liệu | Giữ ánh xạ nguồn–đích, mã giao dịch và chỉ định; soát quyền lại theo phạm vi, xử lý nghi đặt lặp bằng quyết định riêng |
| Ghi đè X v1 bằng nội dung v2 hoặc thu X lần nữa | Đồng nhất sửa phiên bản kết quả với một lần dịch vụ mới; mất dấu bản đã phát hành và thu trùng | Giữ v1, tạo v2 có lý do và phê duyệt, chỉ đổi bản hiện hành sau phát hành; không sinh dòng thu mới chỉ vì đổi phiên bản |

## 14. Bài thực hành

### Đề bài

Sử dụng duy nhất bảng giá và phân bổ của `GDG-801`. Các bài 1, 2 và 3 là **ba ca độc lập**, đều bắt đầu từ dữ liệu ban đầu đã thu 600.000 từ người bệnh và chưa thu bảo hiểm; bài 4 là ca kiểm thử nguồn lực riêng. Độ khó tăng từ tính toán đối chiếu đến xử lý thay đổi và thiết kế kiểm chứng tổng hợp.

1. K và X đã hoàn tất, H chưa bắt đầu. H được duyệt hủy, lệnh hoàn người bệnh mới ở trạng thái đang xử lý. X đã hoàn tất thực hiện nhưng kết quả còn chờ duyệt. Xác định tiến độ gói, tình trạng đầu ra, nghĩa vụ từng bên, tiền thu ròng và khoản còn phải hoàn.
2. Cả ba thành phần đã hoàn tất. Sau đối chiếu, 50.000 trong phần bảo hiểm của X không còn được bảo hiểm chịu. Dữ kiện của ca giả định rằng đã có xác nhận hợp lệ về việc người bệnh chịu thêm đúng 50.000, không thay tổng giá dịch vụ và chưa thu thêm khoản này. Tính nghĩa vụ mới của từng bên, số còn phải thu từng bên và cho biết tiến độ thực hiện có thay đổi không.
3. Cả ba thành phần đã hoàn tất; X có kết quả v1 đã phát hành. Cần sửa thông tin hành chính trên kết quả và tạo v2. Đồng thời phát hiện hồ sơ người bệnh trùng. Liệt kê các liên kết, phiên bản và giao dịch không được mất hoặc tự nhân đôi khi xử lý hai việc này. Có cần thu lại giá X chỉ vì tạo v2 không?
4. Nguồn lực `NL-01` sức chứa một, khung 09:00–09:30 ngày D+2; `CD-903` và `CD-999` đều hợp lệ nhưng chưa giữ chỗ. Hai yêu cầu có mã riêng cùng gửi trước khi yêu cầu đầu tiên nhận phản hồi. Thiết kế chuỗi sự kiện và bảng bằng chứng đầu ra để chứng minh chỉ một yêu cầu chiếm chỗ; bổ sung cách gửi lại yêu cầu thắng mà không tạo lịch mới. Chỉ kiểm thử tuần tự có đủ không?

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

**Câu 1:** Gói `KET_THUC_THIEU`, vì K và X hoàn tất còn H đã hủy. Đầu ra X chưa phát hành nên không được báo đã trả đủ kết quả. Giá trị phải thanh toán hiện tại 600.000, gồm người bệnh 350.000 và bảo hiểm 250.000. Chưa có hoàn thành công nên tiền thu ròng người bệnh vẫn 600.000, khoản còn phải hoàn 250.000. Bảo hiểm còn phải thu 250.000. Trạng thái “hoàn đang xử lý” không thay cho xác nhận tiền hoàn thành công.

**Câu 2:** Giá trị gói vẫn 900.000. Người bệnh chịu `600.000 + 50.000 = 650.000`, đã trả 600.000 nên còn phải thu 50.000. Bảo hiểm chịu `300.000 - 50.000 = 250.000`, chưa trả nên còn phải thu 250.000. Tổng phải thu còn lại là 300.000 nhưng phải tách đúng hai bên. Tiến độ vẫn `KET_THUC_DU`; thay đổi trách nhiệm thanh toán không làm các thành phần đã hoàn tất trở lại chưa thực hiện. Lịch sử điều chỉnh phải giữ căn cứ xác nhận đã nêu trong đề, không mặc định mọi trường hợp từ chối đều chuyển sang người bệnh.

**Câu 3:** Giữ gói giao dịch, ba thành phần, ba chỉ định, các lịch/lượt phục vụ, phân bổ thu và trách nhiệm từng bên. Giữ kết quả v1 nguyên vẹn, liên kết v2 với v1, chỉ đổi bản hiện hành sau khi v2 được duyệt/phát hành. Gộp hồ sơ giữ quan hệ nhận diện nguồn–đích và lịch sử phê duyệt; không gộp hai giao dịch khác nhau thành một, không nhân đôi chỉ định, tiền thu hoặc quyền truy cập. Không thu lại X chỉ vì có v2; mọi khoản tài chính mới cần một nghiệp vụ có căn cứ riêng.

**Câu 4:** Ghi được thời điểm nhận hai yêu cầu, mã yêu cầu riêng, nguồn lực/khung giờ giống nhau, kết quả giữ chỗ và lịch hợp lệ cuối cùng. Tổng sức chứa đã giữ phải không vượt một. Một yêu cầu thành công, yêu cầu còn lại bị xung đột hoặc được xử lý theo cơ chế chờ đã đặc tả, không có hai xác nhận giữ cùng chỗ. Kiểm thử tuần tự chưa đủ để phát hiện lỗi “cả hai cùng đọc thấy chỗ trống”; cần ca đồng thời và ca gửi lại cùng yêu cầu để phân biệt xung đột thật với thao tác lặp.

Ví dụ bảng bằng chứng bài 4: `R-1` và `R-2` cùng xin `NL-01`/khung đã nêu; giả sử `R-1` ghi giữ chỗ `LH-A` thành công thì `R-2` nhận xung đột; gửi lại `R-1` trả `LH-A`, không thêm lịch. Bảng phải có mã yêu cầu, mã chỉ định, khung/sức chứa, kết quả phản hồi và mã lịch; đối chiếu cuối chỉ có một giữ chỗ hiệu lực. Không ấn định yêu cầu nào luôn thắng vì thứ tự xử lý có thể thay đổi giữa các lần thử.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao cùng mã gói danh mục không đủ để kết luận hai giao dịch của một người bệnh là một gói?
2. Một gói gồm hai lần cùng dịch vụ cần nhận diện mỗi lần như thế nào để tránh sử dụng quá số lượng?
3. Khi nào “không còn việc mở” vẫn chưa phải `KET_THUC_DU`?
4. Điều gì xảy ra với khả năng đối chiếu nếu cộng dòng thu cấp gói và các phân bổ thành phần thành tổng đã thu?
5. Vì sao khi bản kết quả v2 còn nháp, v1 không được tự biến mất khỏi bản chính thức?
6. Một quyền “xem gói” có nên mặc nhiên cho thu ngân xem mọi nội dung kết quả trong gói không? Cần xét thêm phạm vi nào?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Mã danh mục chỉ nhận diện cấu hình sản phẩm. Mỗi lần mua có mã giao dịch, phiên bản chốt, tiền thu và quyền sử dụng riêng; gộp chúng sẽ làm mất nghĩa vụ hoặc gộp sai tiền.
2. Mỗi lần cần mã đơn vị sử dụng hoặc bản ghi lần thực hiện riêng, gắn chỉ định, lịch, trạng thái và phân bổ tương ứng. Đếm số lần hoàn tất hợp lệ theo nghĩa vụ đã chốt thay vì đếm theo tên dịch vụ, vì hai lần có thể ở hai lượt khác nhau.
3. Khi ít nhất một nghĩa vụ bắt buộc bị hủy mà không được thay thế hợp lệ. Nếu các phần còn lại hoàn tất, gói kết thúc thiếu; nếu tất cả bị hủy và không phần nào hoàn tất, gói đã hủy toàn bộ. Không loại dòng hủy để làm tỷ lệ hoàn tất tăng giả.
4. Tiền bị đếm hai lần vì các dòng con chỉ chia cùng khoản nhận cấp gói, không phải tiền thu mới. Phải chọn một cấp tính tổng và dùng cấp còn lại để đối chiếu phân bổ, tổng phân bổ bằng đúng khoản thu gốc.
5. Bản nháp chưa qua điều kiện duyệt/phát hành nên chưa có hiệu lực thay thế. Giữ v1 hiện hành đến lúc v2 được phát hành đúng quyền giúp xác định người nhận từng được cung cấp bản nào và tại thời điểm nào.
6. Không. Thu ngân cần dữ liệu thu/hoàn cần thiết, không mặc nhiên cần nội dung kết quả; quyền phải xét hành động, cơ sở, đơn vị, nhiệm vụ và đối tượng. Gói đi qua nhiều đơn vị hoặc hồ sơ đã gộp không làm rộng quyền truy cập.

</details>

## 16. Checklist nghiệm thu

- [ ] Xác nhận gói lưu đúng mã giao dịch, phiên bản, thành phần, số lượng và giá đã chốt; thay v4 không đổi `GDG-801` v3.
- [ ] Mỗi đơn vị sử dụng truy được chỉ định, lịch/lượt thực tế và kết quả nếu áp dụng; hai lần cùng dịch vụ không dùng chung một dấu hoàn tất.
- [ ] Màn hình phân biệt hồ sơ người bệnh, lịch hẹn, lượt phục vụ và chỉ định; không coi lịch dự kiến là lượt đã tiếp nhận.
- [ ] Đặt đồng thời hai yêu cầu vào sức chứa một chỉ sinh tối đa một giữ chỗ hiệu lực; gửi lại cùng mã không thêm lịch.
- [ ] Hủy lịch không tự hủy thành phần; duyệt hủy dịch vụ giải phóng đúng phần giữ chỗ mà không xóa việc khác trong cùng lịch.
- [ ] Ca bắt đầu đồng thời duyệt hủy chỉ chấp nhận chuyển trạng thái hợp lệ trên phiên bản mới nhất; trường hợp đã bắt đầu vào luồng ngoại lệ.
- [ ] Tổng phân bổ ban đầu bằng 900.000 và nghĩa vụ từng bên cân từng dòng; hủy H cho giá trị hiện tại 600.000, người bệnh 350.000, bảo hiểm 250.000.
- [ ] Hoàn H chỉ trả người bệnh 250.000 theo `PT-601`; yêu cầu/thông báo lặp không nhân đôi, lệnh thất bại không làm giảm thu ròng.
- [ ] Sửa X giữ v1, gắn v2 cùng chỉ định và chỉ thay bản hiện hành sau phát hành; có người, lý do, thời điểm và lịch sử người nhận được phép.
- [ ] Gộp `BN-102` vào `BN-101` giữ ánh xạ nguồn–đích và các giao dịch, không xóa chỉ định giống tên, không tự mở thêm quyền hoặc chuyển bên chịu tiền.
- [ ] Báo cáo không cộng cha và con hai lần, không gộp khoản phải thu bảo hiểm vào tiền đã nhận, không hiển thị hủy là hoàn tất đủ.
- [ ] Thử quyền âm tính cho thu ngân sửa kết quả và đơn vị xem ngoài phạm vi; xác nhận bị từ chối, đồng thời hàng đợi hoàn/kết quả/hết hạn còn người phụ trách.

## 17. Kết luận nghiệp vụ

Quản lý gói tốt không phải là gom mọi thứ vào một dòng tổng. Cần giữ quan hệ gói–thành phần nhưng cho từng thành phần có lịch, chỉ định, tiến độ và kết quả riêng; giữ riêng hồ sơ người bệnh với các lần tiếp nhận; chốt phiên bản danh mục; phân bổ rõ trách nhiệm và dòng tiền từng bên.

Khi hủy, sửa kết quả hoặc gộp hồ sơ, hãy hỏi đồng thời: **công việc nào thay đổi, tiền của ai thay đổi, dữ liệu nào phải giữ lịch sử và ai được phép thao tác**. Câu trả lời rõ ở cấp thành phần mới giúp tổng hợp gói đúng, phục vụ tiếp nhận thuận lợi và đối chiếu viện phí không mất dấu.

## 18. Tài liệu tham khảo

Các tài liệu chính thức dưới đây dùng để tra cứu mô hình dữ liệu liên thông. Bài cố định tham chiếu FHIR R4 v4.0.1 để không trộn phiên bản; đây không phải yêu cầu pháp lý phải dùng FHIR, không phải quy định giá, hoàn tiền hoặc quyền lợi bảo hiểm. Quy tắc của `G-01/v3` là chính sách giả lập; thiết kế nghiệp vụ trong bài không phải ánh xạ FHIR bắt buộc 1–1.

1. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html). Tra cứu chỉ định dịch vụ riêng, quan hệ với báo cáo và cách liên kết nhiều yêu cầu; dùng để đối chiếu việc không gom mọi thành phần vào một chỉ định duy nhất.
2. [HL7 FHIR R4 — ChargeItemDefinition](https://hl7.org/fhir/R4/chargeitemdefinition.html). Tra cứu phiên bản, hiệu lực, điều kiện áp dụng và thành phần giá; giúp phân biệt định nghĩa quy tắc tính giá với giao dịch tính phí thực tế, không cung cấp chính sách hoàn gói của bài.
3. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html). Tra cứu liên kết `basedOn` tới yêu cầu và trạng thái báo cáo; dùng để đối chiếu quản lý đầu ra theo chỉ định, không dùng để diễn giải kết quả hoặc chọn dịch vụ.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html). Tra cứu hoạt động, tác nhân và phiên bản tài nguyên đích; hỗ trợ đặc tả bằng chứng thay đổi dữ liệu. Phân biệt nguồn gốc phiên bản với nhật ký truy cập/sự kiện, không coi một trong hai tự thay thế toàn bộ cơ chế kiểm toán.
