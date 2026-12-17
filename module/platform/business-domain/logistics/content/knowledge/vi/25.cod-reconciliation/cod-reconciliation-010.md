# Thực hành truy vết chênh lệch COD qua lần giao, bảng kê và chứng từ nộp tiền

> **Trọng tâm bài học:** Truy vết từng khoản COD từ phần hàng thực nhận và lần giao đến bảng kê, dòng phân bổ và giao dịch nộp tiền. **Nguyên tắc cốt lõi:** Chỉ kết luận khớp khi cả số tiền lẫn liên kết chứng từ được kiểm chứng; tổng tiền bằng nhau không cho phép tự bù chênh lệch hoặc xóa ngoại lệ.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và khoản thu khi dựng chuỗi chứng từ COD.
- Tính bốn lớp tiền phải thu, đã thu, bảng kê và đã phân bổ để xác định đúng loại chênh lệch.
- Kiểm chứng tác động của quét trùng, sự kiện đến sai thứ tự và mất kết nối mà không tạo thêm khoản thu.
- Xác định phần COD phát sinh khi giao một phần dựa trên phần hàng được nhận và phê duyệt cụ thể.
- Lập hồ sơ ngoại lệ có đầu mối, bằng chứng cần bổ sung và tiêu chí đóng đối soát có thể kiểm tra.

Trong đối soát thu hộ, tổng tiền trên bảng kê bằng tổng tiền vào ngân hàng chưa đủ để kết luận đã khớp. Một dòng có thể gắn nhầm lần giao, một khoản thu có thể bị đếm hai lần do quét trùng, hoặc một khoản tiền đã vào tài khoản nhưng chưa có căn cứ phân bổ cho vận đơn nào.

Bài thực hành này đi từ kết quả giao nhận đến khoản thu, dòng bảng kê và giao dịch nộp tiền. Đích đến là giải thích được **tiền của phần hàng nào, phát sinh ở lần giao nào, đã được ghi nhận và nộp theo chứng từ nào, còn thiếu bằng chứng gì**. Phạm vi là phân tích nghiệp vụ logistics, không phải hướng dẫn hạch toán kế toán hay thiết kế hạ tầng thanh toán.

## 1. Xác định đúng đối tượng trước khi cộng tiền

Bốn đối tượng sau không được dùng thay cho nhau:

| Đối tượng | Ý nghĩa trong bài | Sai lệch dễ gặp nếu nhầm |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán của người gửi và người nhận | Lấy toàn bộ giá trị đơn hàng làm số COD phải thu trong một lần giao một phần |
| Kiện hàng | Đơn vị hàng vật lý được quét, bàn giao và giao nhận | Đánh dấu cả vận đơn đã giao chỉ vì một trong hai kiện được giao |
| Vận đơn | Hồ sơ vận chuyển dùng để theo dõi nghĩa vụ giao nhận, có thể bao gồm nhiều kiện | Dùng trạng thái cuối của vận đơn để thay cho lịch sử các lần giao |
| Lần giao | Một lần nhân viên thực hiện việc giao hàng; có kết quả, thời điểm và bằng chứng riêng | Gán tiền của lần giao thành công cho lần giao thất bại trước đó |

Khoản thu cũng cần mã riêng. Một lần giao có thể có nhiều sự kiện quét nhưng không vì vậy mà phát sinh nhiều khoản thu. Một khoản nộp tiền có thể gộp nhiều khoản thu; một khoản thu có thể được nộp thành nhiều đợt nếu quy trình cho phép.

Chuỗi truy vết tối thiểu dưới đây là quan hệ giữa các hồ sơ, không phải thứ tự hệ thống nhận bản tin. Dòng bảng kê và dòng phân bổ được đối chiếu độc lập; lập bảng kê không tự chứng minh tiền đã được nộp.

```mermaid
flowchart LR
    O["Đơn hàng"] --> W["Vận đơn"]
    W --> K["Kiện thuộc vận đơn"]
    W --> A["Lần giao"]
    K --> P["POD xác nhận phần hàng và tiền thu"]
    A --> P
    P --> C["Khoản thu hợp lệ đã loại trùng"]
    C --> B["Dòng và phiên bản bảng kê"]
    C --> N["Dòng phân bổ tiền nộp"]
    T["Giao dịch ngân hàng xác nhận"] --> N
    B --> R["Kết quả đối soát từng liên kết"]
    N --> R
    R --> X["Ngoại lệ cần bằng chứng nếu chưa khớp"]
```

Chiều ngược lại cũng phải đi được: từ một giao dịch ngân hàng, xác định tiền đã được phân bổ cho những khoản thu nào và còn bao nhiêu chưa rõ đối tượng. Không dùng tổng tiền giống nhau làm khóa ghép duy nhất.

## 2. Phạm vi và quy tắc của tình huống

Toàn bộ mã, chứng từ và số liệu dưới đây là **dữ liệu giả định phục vụ học tập**, không phải hồ sơ giao dịch thực tế.

Đội giao nhận T1 cần đối soát ca ngày D tại thời điểm **18:00 ngày D**. Bộ hồ sơ được trích xuất lúc 18:00. Quy ước của riêng tình huống:

- Đơn vị tiền: **VND**. Mọi số tiền là số nguyên đồng, dấu chấm phân tách hàng nghìn.
- Phạm vi tiền: từ người nhận trả COD cho nhân viên giao nhận đến khi tiền được nộp vào tài khoản đơn vị logistics. Chưa xét bước chuyển trả tiền cho người gửi.
- Không có phí vận chuyển, phí COD, hoàn tiền, giảm giá sau giao hoặc bù trừ công nợ trong bộ dữ liệu này. Không được tự thêm khoản khấu trừ để làm khớp số.
- Hạn nộp tiền ca là 17:00. Cần phân biệt nộp tiền đúng hạn với hoàn tất chứng từ phân bổ.
- Các POD được liệt kê là bằng chứng giao hàng hợp lệ trong tình huống, đã xác nhận đúng người nhận, phần hàng nhận và số tiền thu. POD chứng minh khoản thu nhưng **không thay thế bằng chứng tiền đã vào ngân hàng**.
- Giao dịch ngân hàng trong bộ hồ sơ đã được xác nhận ghi có, không phải ảnh chụp lệnh chuyển đang chờ xử lý. Không có giao dịch đảo trong bộ dữ liệu.
- Giao một phần chỉ hợp lệ khi có chấp thuận và cách chia COD rõ ràng. Vận đơn V03 đáp ứng điều kiện đó; không suy rộng rằng mọi vận đơn đều được phép giao một phần.
- Lần giao thất bại không phát sinh khoản thu trong tình huống này. Không tự suy ra quy tắc chung cho dịch vụ có thu phí riêng khi giao thất bại.

Khi thiếu liên kết chứng từ, kết luận phù hợp là “chưa đủ căn cứ xác định” hoặc “chờ bổ sung phân bổ”, không phải tự điền dữ liệu cho cân và cũng không vội quy kết thất thoát.

## 3. Bộ dữ liệu để tự thực hành

### 3.1. Danh mục hàng và COD được phê duyệt

| Đơn hàng | Vận đơn | Kiện thuộc vận đơn | COD toàn bộ vận đơn | Điều kiện liên quan |
|---|---|---|---:|---|
| O01 | V01 | K01 | 300.000 | Giao toàn bộ |
| O02 | V02 | K02 | 500.000 | Có hai lần giao, chỉ lần sau thành công |
| O03 | V03 | K03A, K03B | 400.000 | Cho phép giao một phần; COD của mỗi kiện là 200.000 |
| O04 | V04 | K04 | 150.000 | Giao toàn bộ |
| O05 | V05 | K05 | 250.000 | Giao toàn bộ |

V03 có phê duyệt GP03 từ trước khi giao: nếu người nhận chỉ nhận K03A thì thu 200.000; K03B chưa giao được sẽ được hẹn giao tiếp. Đây là cách phân bổ theo phê duyệt cụ thể, không phải phép chia đều COD mà người đối soát được quyền tự áp dụng.

### 3.2. Nhật ký sự kiện giao nhận

`Mã nguồn` là định danh sự kiện tại thiết bị. Một sự kiện có thể được gửi lại nhiều lần. `Khoản thu` là định danh nghiệp vụ của tiền thu, không phải số thứ tự dòng nhật ký.

| Dòng | Mã nguồn | Vận đơn / lần giao | Kiện và kết quả | Xảy ra ngày D | Hệ thống nhận ngày D | Khoản thu / COD ghi nhận |
|---|---|---|---|---|---|---|
| L01 | E01 | V01 / A011 | K01 giao thành công | 09:10 | 09:10 | C01 / 300.000 |
| L02 | E01 | V01 / A011 | Gửi lại đúng sự kiện L01 | 09:10 | 09:11 | C01 / 300.000 |
| L03 | E02 | V02 / A021 | K02 giao thất bại | 08:30 | 17:40 | Không có / 0 |
| L04 | E03 | V02 / A022 | K02 giao thành công | 11:20 | 11:21 | C02 / 500.000 |
| L05 | E04 | V03 / A031 | K03A giao thành công | 10:05 | 17:30 | C03 / 200.000 |
| L06 | E05 | V03 / A031 | K03B chưa giao được, hẹn lại | 10:06 | 17:31 | Không có / 0 |
| L07 | E06 | V04 / A041 | K04 giao thành công | 12:00 | 12:01 | C04 / 150.000 |
| L08 | E07 | V05 / A051 | K05 giao thành công | 13:00 | 13:02 | C05 / 250.000 |

Nhân viên của A031 mất kết nối; các sự kiện được lưu trên thiết bị rồi đồng bộ khi có mạng. E02 cũng đến muộn. Không coi thứ tự dòng trong tệp hoặc thời điểm hệ thống nhận là thứ tự nghiệp vụ thực tế.

### 3.3. Bằng chứng giao hàng và thu tiền

| Chứng từ | Liên kết | Nội dung được xác nhận |
|---|---|---|
| POD01 | V01, A011, K01, C01 | Nhận đủ K01; thu 300.000 một lần |
| POD02 | V02, A022, K02, C02 | Nhận đủ K02; thu 500.000 ở A022 |
| BB02 | V02, A021 | Giao thất bại; không thu tiền |
| POD03 | V03, A031, K03A, C03; tham chiếu GP03 | Chỉ nhận K03A; thu 200.000; K03B chưa được nhận |
| POD04 | V04, A041, K04, C04 | Nhận đủ K04; thu 150.000 |
| POD05 | V05, A051, K05, C05 | Nhận đủ K05; thu 250.000 |

Không có POD thứ hai hoặc khoản thu thứ hai cho K01. L02 chỉ là bản gửi lại của E01. Tại 18:00 chưa có lần giao thành công tiếp theo cho K03B.

### 3.4. Bảng kê COD BK01, phiên bản 1

BK01 được lập lúc 16:00 ngày D. Bản đang xem là bản đã chốt của lần lập này, chưa được sửa theo hồ sơ đồng bộ muộn.

| Dòng bảng kê | Vận đơn | Lần giao được ghi trên bảng kê | COD trên bảng kê |
|---|---|---|---:|
| BK01-01 | V01 | A011 | 300.000 |
| BK01-02 | V02 | A021 | 500.000 |
| BK01-03 | V03 | A031 | 400.000 |
| BK01-04 | V04 | A041 | 150.000 |
| BK01-05 | V05 | A051 | 200.000 |
| **Tổng** | | | **1.550.000** |

Bảng kê là một nguồn cần đối chiếu, không phải bằng chứng khiến số ghi trên đó mặc nhiên đúng. Không tự suy ra nguyên nhân nhập liệu chỉ từ một dòng lệch tiền.

### 3.5. Tiền vào ngân hàng và hồ sơ phân bổ hiện có

| Chứng từ nộp | Mã giao dịch ngân hàng | Thời điểm ghi có ngày D | Tiền ghi có | Nội dung tham chiếu |
|---|---|---|---:|---|
| PT01 | TX01 | 15:00 | 1.000.000 | BK01 đợt 1 |
| PT02 | TX02 | 16:30 | 400.000 | BK01 đợt 2 |
| **Tổng** | | | **1.400.000** | |

Các dòng phân bổ có chứng từ liên kết hiện có:

| Mã phân bổ | Chứng từ nộp | Khoản thu | Vận đơn / lần giao | Số tiền đã phân bổ |
|---|---|---|---|---:|
| PA01 | PT01 | C01 | V01 / A011 | 300.000 |
| PA02 | PT01 | C02 | V02 / A022 | 500.000 |
| PA03 | PT01 | C03 | V03 / A031 | 200.000 |
| PA04 | PT02 | C04 | V04 / A041 | 100.000 |
| PA05 | PT02 | C05 | V05 / A051 | 250.000 |
| **Tổng** | | | | **1.350.000** |

PT02 còn **50.000 chưa có căn cứ phân bổ đến khoản thu cụ thể**. Tham chiếu “BK01 đợt 2” xác định được nhóm hồ sơ nhưng không đủ để chọn khoản thu bên trong nhóm. Bộ dữ liệu không có chứng từ bổ sung xác nhận 50.000 này thuộc C04 hay một nghĩa vụ khác. Không giả định thêm rằng C04 đã được nộp đủ chỉ vì số chưa phân bổ bằng số thiếu của C04.

PT01 ghi có trước khi E04 được hệ thống nhận không phải tự thân là mâu thuẫn: khoản thu C03 đã xảy ra buổi sáng, còn việc đồng bộ thiết bị diễn ra muộn. Cần đối chiếu thời gian xảy ra, chứng từ thu và thời gian nộp, không chỉ thời gian nhận sự kiện.

## 4. Phạm vi sản phẩm đối soát

Sản phẩm mẫu tại mục 6–9 giải quyết bộ hồ sơ T1 đầu-cuối. Một hồ sơ kết quả đủ dùng cho vận hành cần các thành phần sau:

- Danh sách khoản thu hợp lệ, không đếm trùng và không phát sinh tiền từ lần giao thất bại.
- Trạng thái nghiệp vụ cần giữ cho V02 và V03 tại 18:00; giải thích vì sao không lấy sự kiện đến sau cùng làm kết quả cuối.
- Bảng so sánh theo từng vận đơn và lần giao: COD phải thu đã phát sinh, COD có bằng chứng đã thu, COD trên bảng kê và tiền đã phân bổ từ ngân hàng.
- Danh sách chênh lệch: lệch số tiền bảng kê, sai liên kết lần giao, thiếu phân bổ tiền nộp và thông tin chưa đủ để kết luận.
- Tổng tiền ở từng lớp; kiểm tra liệu “ngân hàng có 1.400.000” có đủ để đóng ca hay không.
- Giải thích khác biệt giữa số liệu có thể thấy qua luồng sự kiện lúc 16:00 và kết quả dựng lại lúc 18:00. Chỉ xét phần luồng sự kiện đã nhận khi phân tích ý này, không giả định POD đã có mặt trong hệ thống lúc 16:00.
- Đề xuất việc cần làm tiếp, người có trách nhiệm xử lý và bằng chứng cần có để đóng từng ngoại lệ.
- Tiêu chí nghiệm thu cho quét trùng, cập nhật sai thứ tự, mất kết nối và giao một phần, tập trung vào tác động vận hành và tiền thu hộ.

Không chỉnh sửa dữ liệu gốc để tạo kết quả. Một hồ sơ tốt có thể còn khoản chưa khớp, miễn chỉ ra chính xác vì sao chưa khớp và thiếu bằng chứng gì. Các bài thực hành độc lập để tự giải được đặt sau sản phẩm mẫu.

## 5. Phương pháp truy vết đề xuất

### 5.1. Khóa phạm vi và giữ dấu vết nguồn

Trước khi xử lý, ghi rõ ca, tuyến, đơn vị tiền, thời điểm chốt và phiên bản bảng kê. Một bảng kê có thể được lập trước khi thiết bị đồng bộ xong. Nếu âm thầm thay bản 16:00 bằng bản mới, người kiểm tra sau sẽ không giải thích được vì sao báo cáo cũ khác báo cáo hiện tại.

Mỗi dòng làm việc nên giữ các tham chiếu: vận đơn, kiện, lần giao, khoản thu, mã nguồn sự kiện, POD, dòng bảng kê, dòng phân bổ và giao dịch ngân hàng. Nếu chưa tìm được một tham chiếu, ghi “chưa xác định” thay vì tạo mã có vẻ hợp lệ.

### 5.2. Dựng lại giao nhận trước, tính nghĩa vụ thu sau

Đi từ kiện đã được người nhận chấp nhận và quy tắc COD được duyệt:

- Kiện được giao toàn bộ: lấy mức COD tương ứng trong hồ sơ có hiệu lực.
- Giao một phần: chỉ tính phần đã giao theo phê duyệt phân bổ. Phần còn lại chưa giao không tự biến thành khoản tiền nhân viên đang giữ.
- Giao thất bại: không lấy COD dự kiến trên vận đơn làm tiền đã thu.
- Nhiều lần giao: giữ riêng kết quả từng lần; gắn tiền vào lần thật sự phát sinh khoản thu.

Thời điểm nhận dữ liệu là thông tin phục vụ kiểm tra độ trễ. Thời điểm nghiệp vụ, quan hệ lần giao và bằng chứng mới là căn cứ dựng diễn biến. Nếu hai nguồn thực sự mâu thuẫn và chưa xác định nguồn hợp lệ thì phải mở ngoại lệ, không tự chọn nguồn thuận tiện để đóng đối soát.

### 5.3. Khử trùng ở đúng cấp

Với L01 và L02, cùng mã nguồn E01, cùng khoản thu C01 và cùng nội dung, chỉ ghi nhận một khoản thu. Vẫn giữ dấu vết bản gửi lại để giải thích nhật ký.

Không dùng quy tắc “cùng vận đơn, cùng số tiền thì bỏ bớt”: một vận đơn có thể có hai lần thu hợp lệ theo hai phần giao khác nhau. Ngược lại, hai dòng có mã thông điệp khác nhau vẫn có thể là bản sao của cùng khoản thu; trường hợp đó cần bằng chứng liên kết nghiệp vụ, không được cộng tự động.

Trong nghiệp vụ, yêu cầu quan trọng là **gửi lại dữ liệu không làm phát sinh thu thêm, nợ thêm hoặc nhiệm vụ thu tiền thêm**. Không cần chọn công nghệ triển khai để phát biểu yêu cầu này.

### 5.4. Đối chiếu bốn lớp tiền độc lập

Với từng khoản thu hoặc phần giao hợp lệ, đặt:

- `R`: COD phải thu đã phát sinh từ phần hàng được chấp nhận.
- `C`: COD có bằng chứng đã thu hợp lệ, đã loại trùng.
- `B`: COD được ghi trên dòng bảng kê tương ứng.
- `N`: tiền ngân hàng đã được xác nhận và có căn cứ phân bổ cho khoản thu đó.

```text
Chênh lệch thu tại điểm giao = R - C
Chênh lệch bảng kê          = B - C
Chênh lệch phân bổ tiền nộp = C - N

Tiền ghi có trong nhóm hồ sơ
  = Tổng tiền đã phân bổ hợp lệ + Tiền chưa phân bổ
```

Trong tình huống không có hoàn tiền hoặc bù trừ này, `C - N > 0` nghĩa là khoản thu chưa được chứng minh đã phân bổ đủ tiền nộp. Nó **chưa tự chứng minh tiền mặt bị mất**. Có thể còn tiền chưa phân bổ, thiếu chứng từ hoặc một vấn đề nộp tiền cần xác minh.

Số `B - C` bằng 0 cũng chưa đủ: BK01-02 đúng số tiền nhưng sai lần giao. Vì vậy cần kiểm tra cả **số tiền** lẫn **định danh liên kết**.

Không cộng nguyên số tiền PT01 vào từng vận đơn có tham chiếu PT01. Phải cộng các dòng phân bổ PA01, PA02, PA03; tổng phân bổ không được vượt số tiền ghi có của PT01. Cùng một giao dịch ngân hàng xuất hiện trên nhiều trang xuất dữ liệu vẫn chỉ được tính một lần theo mã giao dịch đã xác nhận.

### 5.5. Phân loại trước khi yêu cầu điều chỉnh

| Nhóm ngoại lệ | Câu hỏi cần trả lời | Hướng xử lý phù hợp |
|---|---|---|
| Lệch nghĩa vụ thu | Có giao một phần hoặc thay đổi COD được duyệt không? | Kiểm tra phần hàng nhận, phê duyệt và mức COD áp dụng |
| Lệch bằng chứng thu | POD và ghi nhận thu có nhất quán không? | Xác minh chứng từ, giữ nguyên dấu vết nguồn |
| Lệch bảng kê | Số tiền hoặc lần giao trên bảng kê có đúng không? | Lập đề nghị điều chỉnh có tham chiếu bản gốc |
| Thiếu phân bổ | Tiền đã vào ngân hàng nhưng thuộc khoản thu nào? | Bổ sung chi tiết nộp tiền, đối chiếu bàn giao và phê duyệt phân bổ |
| Lệch thời điểm | Dữ liệu xảy ra trước nhưng đến sau mốc chốt? | Ghi nhận dữ liệu đến muộn, đối soát bổ sung theo quy trình |
| Dấu hiệu nộp thiếu thực sự | Không tìm được tiền hoặc chứng từ sau xác minh? | Chuyển người có thẩm quyền xác minh, không tự kết luận trách nhiệm cá nhân |

Một hồ sơ có thể chứa nhiều nhóm ngoại lệ cùng lúc. Việc sửa trạng thái vận đơn không đương nhiên sửa số tiền bảng kê hoặc tạo ra bằng chứng nộp tiền.

---

## 6. Sản phẩm mẫu: Hồ sơ đối soát hoàn chỉnh

Đầu vào là toàn bộ hồ sơ T1 tại mục 2–3, chốt lúc 18:00 ngày D. Đầu ra gồm bảng khoản thu, trạng thái hàng, bảng chênh lệch dưới đây, kèm sổ ngoại lệ ở mục 7 và bộ tiêu chí nghiệm thu ở mục 8. “Hoàn chỉnh” nghĩa là giải thích được cả phần đã khớp và phần chưa đủ căn cứ, không có nghĩa phải đóng được mọi ngoại lệ.

### 6.1. Các khoản thu được công nhận

| Khoản thu | Vận đơn / lần giao | COD phải thu đã phát sinh `R` | COD đã thu `C` | Căn cứ |
|---|---|---:|---:|---|
| C01 | V01 / A011 | 300.000 | 300.000 | POD01; E01 chỉ tính một lần |
| C02 | V02 / A022 | 500.000 | 500.000 | POD02; A021 thất bại không có tiền thu |
| C03 | V03 / A031 | 200.000 | 200.000 | GP03 và POD03; chỉ K03A đã giao |
| C04 | V04 / A041 | 150.000 | 150.000 | POD04 |
| C05 | V05 / A051 | 250.000 | 250.000 | POD05 |
| **Tổng** | | **1.400.000** | **1.400.000** | |

Cả năm khoản có `R - C = 0`. Đây là kết luận về thu tại điểm giao trong phạm vi hồ sơ giả định đã được xác nhận, không phải kết luận mọi tiền thu đã nộp đủ.

Không đưa 200.000 của K03B vào tiền phải nộp của A031: K03B chưa được người nhận chấp nhận và chưa phát sinh khoản thu theo quy tắc đã cho. Không được dùng khoản này làm “thiếu COD” của nhân viên trong lần giao hiện tại.

### 6.2. Trạng thái cần giữ

**V02:** A021 thất bại lúc 08:30; A022 thành công lúc 11:20. E02 đến hệ thống lúc 17:40 phải được gắn lại A021. Nó không được kéo kết quả giao hiện hành của V02 từ đã giao thành giao thất bại. C02 vẫn thuộc A022.

**V03:** tại 18:00, vận đơn mới giao một phần. K03A đã giao, K03B chưa giao và chờ hẹn lại. Có C03 bằng 200.000, không phải 400.000. Việc L06 được nhận sau L05 không khiến kết quả giao K03A bị xóa; đây là kết quả của hai kiện trong cùng lần giao.

Nếu màn hình chỉ cho phép một trạng thái vận đơn, BA phải làm rõ cách thể hiện “giao một phần” và phần việc còn lại. Không chấp nhận việc che mất kiện chưa giao bằng nhãn “đã giao”, hoặc che mất khoản đã thu bằng nhãn “giao thất bại”.

### 6.3. Bảng chênh lệch theo đối tượng

`N` được tổng hợp từ các dòng phân bổ có căn cứ, không từ tổng tiền ngân hàng chia theo tỷ lệ tùy ý.

| Vận đơn | `R` | `C` | `B` | `N` | `B - C` | `C - N` | Ngoại lệ định danh |
|---|---:|---:|---:|---:|---:|---:|---|
| V01 | 300.000 | 300.000 | 300.000 | 300.000 | 0 | 0 | Không |
| V02 | 500.000 | 500.000 | 500.000 | 500.000 | 0 | 0 | BK01-02 ghi A021 thay vì A022 |
| V03 | 200.000 | 200.000 | 400.000 | 200.000 | +200.000 | 0 | BK01-03 chưa phản ánh phần hàng đã giao |
| V04 | 150.000 | 150.000 | 150.000 | 100.000 | 0 | +50.000 | Chưa có phân bổ đủ cho C04 |
| V05 | 250.000 | 250.000 | 200.000 | 250.000 | -50.000 | 0 | BK01-05 thấp hơn khoản thu có chứng từ |
| **Tổng** | **1.400.000** | **1.400.000** | **1.550.000** | **1.350.000** | **+150.000** | **+50.000** | |

Ở bảng này, V02 được gom về vận đơn để nhìn số tiền, nhưng phải giữ ngoại lệ lần giao. Nếu đối soát theo khóa chính xác `vận đơn + lần giao`, BK01-02 là dòng 500.000 ở A021 không có khoản thu tương ứng, còn C02 ở A022 thiếu dòng bảng kê đúng liên kết. Không xóa hai ngoại lệ đó bằng cách chỉ đối chiếu ở cấp vận đơn.

Các phép kiểm tra tổng:

```text
COD đã thu:
300.000 + 500.000 + 200.000 + 150.000 + 250.000 = 1.400.000

COD trên bảng kê:
300.000 + 500.000 + 400.000 + 150.000 + 200.000 = 1.550.000

Tiền đã phân bổ:
300.000 + 500.000 + 200.000 + 100.000 + 250.000 = 1.350.000

PT01: 1.000.000 - (300.000 + 500.000 + 200.000) = 0 chưa phân bổ
PT02:   400.000 - (100.000 + 250.000)           = 50.000 chưa phân bổ

Tiền ngân hàng ghi có = 1.350.000 đã phân bổ + 50.000 chưa phân bổ
                      = 1.400.000
```

Kết luận: tiền ghi có bằng tiền đã thu ở cấp tổng, nhưng ca **chưa đủ căn cứ đóng đối soát hoàn toàn**. C04 thiếu phân bổ 50.000; PT02 có 50.000 chưa rõ đối tượng; bảng kê còn sai số tiền và sai lần giao. Không được tự gán hai số 50.000 cho nhau.

Hai giao dịch ngân hàng ghi có trước 17:00. Vì vậy bộ hồ sơ không đủ để kết luận V04 nộp tiền muộn hoặc làm mất 50.000. Điều đã chứng minh được là liên kết phân bổ cho C04 chưa đầy đủ tại mốc kiểm tra.

### 6.4. Vì sao số liệu lúc 16:00 khác lúc 18:00?

Nếu chỉ nhìn các sự kiện đã đến hệ thống lúc 16:00 và loại trùng E01, hệ thống nhìn thấy C01, C02, C04, C05: tổng **1.200.000**. E04 của C03 chưa đến. Khi đó, chênh giữa BK01 phiên bản 1 và tiền thu nhìn thấy qua luồng này là:

```text
1.550.000 - 1.200.000 = 350.000
```

Sau khi nhận E04 và kiểm tra POD03, tổng khoản thu hợp lệ là 1.400.000. So với bản BK01 cũ, chênh còn 150.000. Phần thay đổi 200.000 là khoản thu đã xảy ra nhưng dữ liệu đến muộn, không phải tiền mới được thu lúc 17:30.

E02 đến lúc 17:40 không làm giảm 500.000 của C02: nó thuộc lần thất bại A021, không phủ nhận A022. Nếu xử lý “bản tin nhận cuối cùng thắng”, hệ thống có thể làm sai cả trạng thái giao và danh sách tiền cần đối soát.

Báo cáo phải thể hiện rõ “tính theo dữ liệu nhận đến thời điểm nào”. Khi đối soát bổ sung, giữ tham chiếu kết quả cũ và lý do thay đổi. Không sửa lùi thời điểm nhận E04 thành 10:05 để che độ trễ đồng bộ.

### 6.5. Vì sao chọn cấu trúc hồ sơ này?

1. **Tách khoản thu khỏi dòng quét:** C01 chỉ tồn tại một lần dù E01 được gửi lại. Thiết kế này giữ lịch sử thiết bị nhưng không làm tăng nghĩa vụ nộp tiền khi mất mạng và đồng bộ lại.
2. **Đối chiếu cả định danh lẫn số tiền:** V02 đúng 500.000 ở cấp vận đơn nhưng sai lần giao trên bảng kê. Giữ liên kết A021/A022 giúp người xử lý sửa đúng chứng từ thay vì tạo một khoản thu mới để bù dòng chưa ghép.
3. **Tách tiền ghi có khỏi tiền đã phân bổ:** PT02 còn 50.000 chưa rõ đối tượng trong khi C04 thiếu 50.000. Hai ngoại lệ vẫn mở vì bằng số không phải bằng chứng chúng thuộc nhau; bộ phận đối soát biết chính xác phải xin chứng từ nào.
4. **Giữ hai mốc thời gian và phiên bản bảng kê:** E04 xảy ra trước khi lập BK01 nhưng đến sau. So sánh báo cáo 16:00 với bản dựng 18:00 giải thích được biến động 200.000 mà không sửa dấu thời gian nguồn hay viết đè bản chốt cũ.

Nhánh biên của sản phẩm mẫu là giao một phần V03: nghĩa vụ thu 200.000 thuộc K03A, còn K03B là phần hàng chờ xử lý tiếp. Nếu thiếu GP03 hoặc POD03 không xác nhận rõ phần hàng nhận, hồ sơ phải chuyển sang ngoại lệ xác minh thay vì tự chia COD; kết quả tính toán mẫu khi đó không còn đủ căn cứ áp dụng.

## 7. Hồ sơ ngoại lệ và việc phải làm tiếp

Mỗi ngoại lệ cần một người chịu trách nhiệm tiếp nhận, hành động tiếp theo và điều kiện đóng. Bảng dưới là phân công đề xuất cho tình huống, cần được thống nhất với mô hình vận hành thực tế.

| Mã | Phát hiện đã có căn cứ | Đầu mối xử lý đề xuất | Bằng chứng và điều kiện đóng |
|---|---|---|---|
| EX01 | BK01-02 gắn 500.000 vào A021, trong khi khoản thu thuộc A022 | Nhân sự lập bảng kê cùng điều phối giao nhận | Đối chiếu POD02, BB02 và C02; lập điều chỉnh liên kết sang A022, không tạo thêm tiền thu |
| EX02 | BK01-03 cao hơn khoản thu hợp lệ 200.000 | Nhân sự lập bảng kê, người kiểm soát giao một phần | GP03, POD03, kết quả từng kiện; điều chỉnh dòng còn 200.000; giữ phần K03B cho lượt xử lý sau |
| EX03 | BK01-05 thấp hơn POD05 và C05 là 50.000 | Nhân sự lập bảng kê | Xác nhận căn cứ 250.000; điều chỉnh dòng từ 200.000 lên 250.000; ghi nguyên nhân sau khi xác minh, không đoán nguyên nhân |
| EX04 | C04 mới được phân bổ 100.000 trên tổng thu 150.000 | Bộ phận thu ngân/đối soát phối hợp người nộp | Bổ sung chi tiết bàn giao và nộp tiền; chỉ đóng khi 50.000 còn lại được liên kết bằng chứng hợp lệ hoặc xử lý theo kết luận được duyệt |
| EX05 | PT02 còn 50.000 chưa phân bổ | Bộ phận đối soát tiền nộp | Xác định đối tượng từ chứng từ gốc; ghi nhận phân bổ có phê duyệt và không vượt số ghi có; không mặc định thuộc C04 |

EX04 và EX05 có thể liên quan nhưng chưa được chứng minh là cùng một vấn đề. Liên kết chúng để điều tra chung là hợp lý; tự đóng cả hai chỉ vì số tiền bằng nhau thì không hợp lý.

Nếu bổ sung được bằng chứng hợp lệ xác nhận 50.000 của PT02 thuộc C04, có thể tạo dòng phân bổ bổ sung tham chiếu PT02 và C04. Đây là **điều kiện có thể xảy ra**, chưa phải kết quả của bài thực hành. Nếu chứng từ chứng minh khoản tiền thuộc nơi khác, C04 vẫn cần được xác minh riêng.

Việc điều chỉnh BK01 nên tạo bản hoặc chứng từ điều chỉnh có dấu vết, theo quyền đã được quy định. Sau các điều chỉnh có căn cứ EX01–EX03, số tiền bảng kê dự kiến là:

```text
1.550.000 - 200.000 + 50.000 = 1.400.000
```

Đổi A021 thành A022 không thay tổng tiền. Bảng kê đã đúng tổng vẫn không giải quyết tự động EX04–EX05. Bài tập chỉ đề xuất điều chỉnh, không coi các điều chỉnh hoặc phê duyệt chưa có là đã thực hiện.

## 8. Quy tắc nghiệp vụ và tiêu chí nghiệm thu rút ra từ ca

Các tiêu chí dưới đây dùng số liệu của tình huống để kiểm chứng hành vi vận hành, không quy định giải pháp kỹ thuật cụ thể.

### 8.1. Gửi lại cùng sự kiện không tăng tiền thu

**Cho trước:** E01 của V01/A011 đã tạo khoản thu C01 bằng 300.000.

**Khi:** thiết bị gửi lại E01 với cùng nội dung như L02.

**Thì:** danh sách khoản thu vẫn có một C01 bằng 300.000; bảng kê không tăng thêm 300.000; không tạo thêm yêu cầu nhân viên nộp tiền. Nhật ký vẫn truy ra được lần gửi lại và lý do không ghi nhận thêm.

Nếu bản gửi lại cùng mã nhưng khác số tiền, hệ thống phải đưa vào xử lý xung đột theo thẩm quyền, không im lặng ghi đè hoặc bỏ qua sự khác biệt.

### 8.2. Cập nhật đến muộn không làm lùi sai kết quả giao

**Cho trước:** A022 đã giao thành công và có C02/POD02 bằng 500.000.

**Khi:** E02 về A021 thất bại lúc 08:30 được nhận lúc 17:40.

**Thì:** A021 được bổ sung lịch sử thất bại; A022 và khoản thu C02 vẫn giữ nguyên; V02 không bị chuyển ngược thành chưa giao chỉ vì bản tin E02 đến sau. Nhân sự đối soát xem được cả hai thời điểm xảy ra và nhận dữ liệu.

### 8.3. Mất kết nối phải được phản ánh bằng độ trễ, không bằng tiền giả định

**Cho trước:** C03 xảy ra lúc 10:05 nhưng chưa đến hệ thống lúc 16:00.

**Khi:** đối soát ca trước khi nhận dữ liệu đồng bộ.

**Thì:** báo cáo cho biết chưa đầy đủ dữ liệu của lần giao liên quan; không tự tạo khoản thu 400.000 từ COD toàn vận đơn, cũng không kết luận chắc chắn không thu tiền chỉ vì chưa có bản tin.

**Khi tiếp theo:** E04 và POD03 được tiếp nhận, xác minh.

**Thì:** ghi nhận một C03 bằng 200.000 theo thời điểm nghiệp vụ, giữ thời điểm nhận 17:30; chỉ bổ sung phần thiếu, không nhân đôi khoản thu khi chạy lại đối soát. Đối soát bổ sung phải giải thích được biến động so với báo cáo 16:00.

### 8.4. Giao một phần phải giữ phần hàng và phần COD còn lại

**Cho trước:** V03 có hai kiện, GP03 cho phép thu 200.000 khi chỉ giao K03A.

**Khi:** POD03 xác nhận chỉ K03A được nhận.

**Thì:** phát sinh nghĩa vụ thu và khoản thu 200.000 cho A031; K03B còn chờ giao; vận đơn thể hiện giao một phần. Không đánh dấu cả hai kiện đã giao và không đưa COD 200.000 của K03B vào tiền phải nộp của A031.

Nếu thiếu phê duyệt phân bổ COD, đưa lần giao vào ngoại lệ xác minh; không tự chia COD theo số kiện, khối lượng hoặc tỷ lệ giá trị chưa được chấp thuận.

### 8.5. Tiền vào ngân hàng không tự giải quyết khoản thu thiếu liên kết

**Cho trước:** PT02 ghi có 400.000; PA04 và PA05 mới phân bổ 350.000.

**Khi:** chạy đối soát lúc 18:00.

**Thì:** hiển thị riêng 50.000 chưa phân bổ và C04 thiếu phân bổ 50.000. Không tự bù chỉ dựa trên việc bằng số. Mọi phân bổ bổ sung phải có đối tượng, chứng từ căn cứ, người thực hiện và dấu vết phê duyệt theo quyền.

Tổng phân bổ cho PT02 không được vượt 400.000. Việc dùng một phần PT02 cho khoản thu khác phải làm giảm đúng số còn có thể phân bổ; không cho phép cùng một 50.000 đóng hai nghĩa vụ.

### 8.6. Sửa bảng kê không xóa lịch sử đã đối soát

**Cho trước:** BK01 phiên bản 1 có tổng 1.550.000 và các sai lệch đã chỉ ra.

**Khi:** người có quyền duyệt các điều chỉnh EX01–EX03.

**Thì:** xem được giá trị trước/sau, người duyệt, căn cứ POD/GP và liên kết phiên bản hoặc chứng từ điều chỉnh. Bảng kê sau sửa đúng 1.400.000 nhưng EX04–EX05 chỉ được đóng khi có căn cứ riêng, không vì tổng bảng kê đã bằng ngân hàng.

## 9. Cách trình bày kết luận cho vận hành

Một kết luận dùng được không chỉ ghi “lệch 150.000”. Cần chỉ rõ lớp dữ liệu và tình trạng xử lý. Có thể trình bày kết quả của bài như sau:

> Tại 18:00 ngày D, xác nhận năm khoản thu hợp lệ với tổng 1.400.000 VND. BK01 phiên bản 1 ghi 1.550.000 VND, cao ròng 150.000 VND do V03 ghi cao 200.000 và V05 ghi thấp 50.000; riêng V02 đúng số tiền nhưng sai liên kết lần giao. Ngân hàng đã ghi có 1.400.000 VND trước hạn nộp, trong đó 1.350.000 VND có phân bổ đến khoản thu và 50.000 VND của PT02 còn chưa phân bổ. C04 thiếu phân bổ 50.000 VND. Chưa có căn cứ xác nhận 50.000 VND chưa phân bổ thuộc C04, nên chưa đóng hai ngoại lệ này và chưa kết luận thất thoát hoặc nộp muộn. Đề nghị xử lý điều chỉnh bảng kê và bổ sung chứng từ phân bổ theo các ngoại lệ đã liệt kê.

Điểm cốt lõi của truy vết COD là giữ được quan hệ giữa **phần hàng đã giao, lần giao phát sinh thu, khoản thu, dòng bảng kê và dòng tiền nộp**. Tổng bằng nhau là một phép kiểm tra, không thay thế cho bằng chứng của từng liên kết.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Cộng L01 và L02 thành 600.000 vì có hai dòng nhật ký | Nhầm bản gửi lại với khoản thu mới; nhân viên bị yêu cầu nộp thêm tiền không thu | Đối chiếu E01, C01 và POD01; giữ hai dấu vết truyền nhưng chỉ một khoản thu 300.000. Nếu cùng mã mà khác nội dung thì mở xung đột, không tự bỏ dòng |
| 2 | Cho E02 nhận lúc 17:40 chuyển V02 thành giao thất bại | Dùng thứ tự tiếp nhận thay diễn biến từng lần giao; che mất kết quả A022 và khoản thu C02 | Gắn E02 về A021, giữ A022 thành công; xem cả thời điểm xảy ra và tiếp nhận, không lấy bản tin cuối cùng làm trạng thái chung |
| 3 | Ghi V03 phải nộp 400.000 dù chỉ nhận K03A | Lấy COD toàn vận đơn thay nghĩa vụ từ phần hàng được nhận; tạo thiếu tiền giả 200.000 | Dùng GP03 và POD03 xác định R = C = 200.000; giữ K03B chờ giao và không tự chia lại COD nếu thiếu phê duyệt |
| 4 | Đóng C04 bằng 50.000 còn thừa ở PT02 | Ghép chỉ dựa trên số bằng nhau; có thể lấy tiền của nghĩa vụ khác và làm mất dấu điều tra | Giữ riêng EX04 và EX05; xin chi tiết nộp tiền, bàn giao và phê duyệt phân bổ. Chỉ tạo dòng bổ sung khi có liên kết chứng từ hợp lệ |
| 5 | Kết luận BK01-02 đúng vì 500.000 bằng POD02 | Chỉ so số tiền ở cấp vận đơn; bỏ sót liên kết nhầm lần thất bại A021 | Đối chiếu thêm vận đơn + lần giao + khoản thu; sửa liên kết sang A022 bằng bản điều chỉnh có dấu vết, không tạo thêm C02 |
| 6 | Viết đè BK01 hoặc sửa thời điểm nhận E04 để mọi báo cáo giống nhau | Ưu tiên làm khớp hình thức; không thể giải thích biến động và trách nhiệm bàn giao dữ liệu | Giữ BK01 bản 16:00, giữ thời điểm nhận 17:30; tạo kết quả đối soát bổ sung có căn cứ và so sánh trước/sau. Không sửa chứng từ nguồn để che chênh lệch |

## Bài thực hành

Bốn bài dưới đây là **bốn tình huống giả định độc lập**, không cộng gộp với nhau hoặc với T1. Đơn vị là VND; không có phí, hoàn tiền, bù trừ hay giao dịch đảo. POD được nêu đều hợp lệ về người nhận, phần hàng và số thu; giao dịch ngân hàng được nêu đều đã ghi có. Chỉ dùng các chứng từ được cung cấp, không tự bổ sung phê duyệt hoặc phân bổ.

1. **Truy vết ca khớp cơ bản.** O11 có V11, một kiện K11, COD được duyệt 180.000. A111 giao đủ K11 và thu một khoản C11 là 180.000, có E11 và POD11. BK11-01 ghi đúng V11/A111/C11, 180.000. TX11 ghi có 100.000, TX12 ghi có 80.000; PA11 phân bổ toàn bộ TX11 cho C11, PA12 phân bổ toàn bộ TX12 cho C11, đều có chứng từ liên kết. Tất cả hoàn tất trước mốc chốt và đúng hạn nộp. **Đầu ra:** Một dòng R/C/B/N, các chênh lệch, chuỗi liên kết chứng từ và kết luận có thể đóng đối soát tiền của C11 hay chưa, nêu lý do.

2. **Quét gửi lại và sai thứ tự lần giao.** O12/V12/K12 có COD 240.000. E121 thuộc A121 thất bại lúc 08:00 nhưng nhận lúc 17:30; biên bản BB12 xác nhận không thu. E122 thuộc A122 thành công lúc 10:00, nhận lúc 10:01; POD12 xác nhận C12 thu 240.000. E122 được gửi lại nguyên nội dung lúc 10:02. BK12-01 ghi V12/A121, 240.000; TX13 ghi có 240.000 và PA13 có căn cứ phân bổ đủ cho C12 ở A122. Chốt lúc 18:00. **Đầu ra:** Danh sách khoản thu sau loại trùng, trạng thái từng lần giao và vận đơn, một dòng R/C/B/N ở cấp vận đơn, ngoại lệ định danh và hai tiêu chí Cho trước–Khi–Thì cho gửi lại/sự kiện đến muộn.

3. **Giao một phần, mất kết nối.** O23/V23 có K23A và K23B, COD toàn bộ 300.000. GP23 cho phép chỉ nhận K23A với COD 90.000, còn K23B là 210.000. A231 xảy ra lúc 09:00: POD23 xác nhận chỉ nhận K23A, C23 thu 90.000; K23B hẹn lại. E23 và POD23 được hệ thống tiếp nhận, kiểm chứng lúc 18:10 do thiết bị mất kết nối; trước đó luồng sự kiện chưa có khoản thu nào cho V23. BK23 bản lập lúc 16:00 ghi A231, 300.000. TX23 ghi có 90.000 lúc 15:00; tại mốc 19:00 có PA23 hợp lệ phân bổ đủ cho C23. **Đầu ra:** Phân biệt khoản thu nhìn thấy riêng qua luồng sự kiện lúc 17:00 với khoản thu dựng lại lúc 19:00; lập R/C/B/N ở 19:00, chênh lệch bảng kê, trạng thái hàng và đề nghị điều chỉnh có căn cứ. Nêu rõ điều gì không được suy ra từ việc chưa có sự kiện lúc 17:00.

4. **Thiết kế hồ sơ xử lý thiếu tiền liên kết.** Hai vận đơn V41 và V42 đều giao toàn bộ, lần giao lần lượt A411/A421; POD41/C41 xác nhận thu 120.000, POD42/C42 xác nhận thu 280.000. COD được duyệt bằng đúng các khoản đã thu; BK41 ghi đúng hai lần giao và số tiền này. Tại mốc chốt 18:00, chỉ có TX41 ghi có 350.000 lúc 16:30; PA41 phân bổ 120.000 cho C41, PA42 phân bổ 180.000 cho C42, có căn cứ. Không có chứng từ khác; hạn nộp là 17:00. **Đầu ra:** Bảng R/C/B/N từng khoản và tổng, số ghi có chưa phân bổ, chênh tổng ghi có so với tổng thu; hồ sơ ngoại lệ có đầu mối, bằng chứng cần có và điều kiện đóng. Viết hai tiêu chí Cho trước–Khi–Thì ngăn tự bù theo số tiền và ngăn phân bổ vượt TX41; kết luận điều gì đã biết/chưa đủ căn cứ, không quy kết cá nhân.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

1. **Bài 1:** R = C = B = N = 180.000; R − C = B − C = C − N = 0. Chuỗi là O11 → V11/K11/A111 → E11, POD11, C11 → BK11-01; C11 được liên kết qua PA11/TX11 là 100.000 và PA12/TX12 là 80.000. Có thể đóng đối soát tiền C11 trong phạm vi đề vì đủ bằng chứng thu, đúng liên kết bảng kê, tiền phân bổ đủ và đúng hạn. Hai lần nộp không tạo hai khoản thu, cũng không được cộng toàn bộ 180.000 cho mỗi giao dịch.

2. **Bài 2:** Chỉ có C12 = 240.000; E122 gửi lại không tạo khoản thu mới. A121 thất bại, không thu; A122 thành công, V12 đã giao đủ. Ở cấp vận đơn, R = C = B = N = 240.000, mọi chênh số tiền bằng 0 nhưng BK12-01 sai liên kết A121. Cần đề nghị điều chỉnh về A122 có tham chiếu POD12/BB12, không sửa nguyên bản hoặc tạo thêm tiền. Hai tiêu chí:
   - Cho trước E122 đã ghi C12 = 240.000; khi nhận lại nguyên E122; thì vẫn chỉ một C12, không tăng bảng kê hoặc nhiệm vụ nộp, và còn dấu vết gửi lại.
   - Cho trước A122 đã thành công có POD12; khi nhận E121 lúc 17:30; thì bổ sung lịch sử A121 thất bại nhưng không làm lùi V12, không xóa C12 và vẫn xem được cả hai mốc thời gian. Lý do là sự kiện muộn thuộc lần giao khác, không phủ nhận bằng chứng của A122.

3. **Bài 3:** Lúc 17:00, riêng luồng sự kiện chưa nhìn thấy khoản thu của V23, tức tổng thu đã nhận qua luồng này là 0; không đồng nghĩa người nhận chưa trả tiền hay nhân viên thu 0. Lúc 19:00, R = C = N = 90.000, B = 300.000; R − C = 0, B − C = +210.000, C − N = 0. K23A đã giao, K23B chưa giao; V23 giao một phần. Đề nghị điều chỉnh BK23 còn 90.000 dựa trên GP23/POD23, giữ bản 16:00 và lý do bổ sung muộn. Khoản 210.000 của K23B chưa phát sinh thu tại A231, không phải tiền thiếu nộp. Tiền ghi có lúc 15:00 trước lúc hệ thống nhận E23 là hợp lý với khoản thu xảy ra 09:00; không sửa thời điểm nhận để làm thứ tự trông thuận mắt.

4. **Bài 4:** Bảng kết quả:

   | Khoản thu | R | C | B | N | C − N |
   |---|---:|---:|---:|---:|---:|
   | C41/A411 | 120.000 | 120.000 | 120.000 | 120.000 | 0 |
   | C42/A421 | 280.000 | 280.000 | 280.000 | 180.000 | 100.000 |
   | Tổng | 400.000 | 400.000 | 400.000 | 300.000 | 100.000 |

   R − C và B − C đều bằng 0. TX41 còn 350.000 − 300.000 = 50.000 chưa phân bổ; tổng ghi có thấp hơn tổng thu 50.000. Khoản C42 thiếu liên kết 100.000 gồm một vấn đề phân bổ chưa xác định và khả năng còn thiếu tiền nộp/chứng từ khác cần xác minh, không được mặc định 50.000 chưa phân bổ thuộc C42. Không cộng các khoảng thiếu chồng nhau thành 200.000.

   | Ngoại lệ | Đầu mối đề xuất | Bằng chứng cần có và điều kiện đóng |
   |---|---|---|
   | C42 thiếu phân bổ 100.000 | Thu ngân phối hợp người nộp và đối soát | Chi tiết bàn giao/nộp tiền và giao dịch đã ghi có; chỉ đóng khi có phân bổ hợp lệ đủ 280.000 hoặc kết luận xử lý được duyệt |
   | TX41 còn 50.000 chưa rõ đối tượng | Đối soát tiền nộp | Chứng từ xác định khoản thu sở hữu số tiền; dòng phân bổ có căn cứ và phê duyệt theo quyền, không vượt TX41 |
   | Tổng ghi có thiếu 50.000 so với tổng thu tại mốc chốt | Quản lý ca phối hợp thu ngân | Kiểm tra tiền bàn giao, giao dịch còn thiếu và phạm vi tra soát; cập nhật tình trạng, thời điểm nộp thực tế hoặc xử lý được duyệt, không tự ghi nhận giao dịch chưa có |

   Hai tiêu chí: (a) Cho trước C42 thiếu liên kết và TX41 còn tiền chưa phân bổ; khi chạy đối soát mà không có chứng từ chỉ đích; thì giữ hai ngoại lệ mở, không tự dùng khoản dư để đóng C42. (b) Cho trước TX41 đã phân bổ 300.000 trên 350.000; khi yêu cầu phân bổ thêm 60.000; thì không chấp nhận vì vượt số còn phân bổ 50.000; nếu có căn cứ phân bổ thêm đúng 50.000 thì vẫn không được đóng C42 vì còn thiếu 50.000. Chưa thể đóng ca: bộ hồ sơ chứng minh thiếu tiền ghi có 50.000 tại mốc kiểm tra và thiếu liên kết như trên, nhưng chưa xác định nguyên nhân hay trách nhiệm cá nhân. Không kết luận toàn bộ 100.000 là tiền mặt bị mất hoặc toàn bộ đã nộp đúng hạn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai tổng tiền bằng nhau vẫn có thể che một sai lệch quan trọng trong đối soát COD?
2. Hai dòng cùng vận đơn và cùng số tiền có đủ căn cứ coi là trùng khoản thu không? Cần kiểm tra gì thêm?
3. POD hợp lệ và xác nhận ghi có ngân hàng chứng minh hai việc khác nhau như thế nào?
4. Một khoản nộp được ghi có trước lúc hệ thống nhận bản tin thu tiền có nhất thiết là mâu thuẫn không? Vì sao?
5. Chênh lệch C − N dương cho phép kết luận gì, và chưa cho phép quy kết điều gì?
6. Có thể đóng đối soát tiền của phần hàng đã giao trong khi vận đơn còn một kiện chờ giao không? Cần phân biệt hai trạng thái nào?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Hai dòng sai có thể bù số cho nhau, hoặc dòng đúng số nhưng sai lần giao như BK01-02. Vì vậy phải đối chiếu ở từng khoản thu, phần hàng và liên kết chứng từ trước khi kiểm tổng; tổng khớp chỉ là điều kiện cần trong phạm vi bài.
2. Chưa đủ. Cần mã sự kiện, khoản thu, lần giao, phần hàng và POD; một vận đơn có thể có các khoản thu hợp lệ bằng nhau ở những phần giao khác nhau. Chỉ loại bản gửi lại khi có căn cứ, và phải mở xung đột nếu cùng mã nhưng khác nội dung.
3. POD xác nhận phần hàng được nhận và khoản tiền thu tại điểm giao theo phạm vi đề. Ghi có ngân hàng xác nhận tiền đã vào tài khoản; vẫn cần dòng phân bổ có căn cứ để biết tiền thuộc khoản thu nào. Không chứng từ nào tự thay thế toàn bộ chuỗi chứng minh của chứng từ kia.
4. Không nhất thiết. So thời điểm thu thực tế với thời điểm ghi có, đồng thời kiểm chứng liên kết POD/khoản thu/phân bổ. Thiết bị có thể thu trước rồi gửi bản tin muộn do mất mạng; chỉ so thời điểm hệ thống nhận sẽ đánh giá sai thứ tự nghiệp vụ.
5. Nó chứng minh phần tiền đã thu chưa được chứng minh đã phân bổ đủ vào khoản nộp tại mốc xét. Có thể thiếu phân bổ, thiếu chứng từ hoặc có vấn đề nộp tiền; chưa tự chứng minh mất tiền, gian lận hay lỗi của một cá nhân. Cần điều tra theo hồ sơ ngoại lệ và thẩm quyền.
6. Có thể, nếu quy trình cho phép chốt phạm vi phần đã giao, nghĩa vụ COD của phần đó đã xác định đúng và mọi chứng từ/tiền nộp đã khớp. Trạng thái đối soát tiền khác trạng thái hoàn thành vận chuyển: kiện còn lại vẫn chờ giao, không được đánh dấu đã giao hoặc đã thu tiền. Riêng T1 chưa thể đóng hoàn toàn vì EX04–EX05 và điều chỉnh bảng kê còn chưa xử lý đủ căn cứ.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ ca, đơn vị tiền, mốc dữ liệu nhận đến và phiên bản bảng kê, đủ để tái dựng cùng một kết quả.
- [ ] Mỗi khoản thu truy được về đúng vận đơn, lần giao, kiện được nhận, POD và mức COD được duyệt; lần thất bại không tự sinh tiền.
- [ ] Kiểm tra gửi lại E01 không tăng C01, bảng kê hoặc yêu cầu nộp; cùng mã khác nội dung tạo ngoại lệ có dấu vết.
- [ ] Kiểm tra E02 đến muộn chỉ cập nhật A021, không làm lùi A022 hoặc xóa C02; giữ cả thời điểm xảy ra và tiếp nhận.
- [ ] Đối chiếu V03 chỉ phát sinh 200.000 cho K03A theo GP03; K03B vẫn chờ giao và không tạo thiếu nộp giả.
- [ ] Tính riêng R, C, B, N và so cả số tiền lẫn định danh; không bỏ qua sai lần giao chỉ vì tổng khớp.
- [ ] Kiểm từng giao dịch ngân hàng chỉ tính một lần, tổng phân bổ không vượt ghi có và tiền chưa phân bổ được hiển thị riêng.
- [ ] Không tự ghép 50.000 chưa phân bổ của PT02 vào C04; điều kiện đóng EX04–EX05 yêu cầu chứng từ xác định đối tượng.
- [ ] Báo cáo bổ sung giải thích được biến động 200.000 do E04 đến muộn, không viết đè BK01 bản 16:00 hoặc sửa dấu thời gian nguồn.
- [ ] Mỗi ngoại lệ có đầu mối, hành động, bằng chứng và điều kiện đóng; kết luận tách nộp đúng hạn, đủ liên kết và hoàn tất giao hàng, không quy kết vượt bằng chứng.

## Tài liệu tham khảo

1. [Vietnam Post – Bưu kiện, mục Dịch vụ giá trị gia tăng](https://vnpost.vn/vi/dich-vu/chuyen-phat-trong-nuoc-dn/buu-kien). Tra cứu mô tả phát hàng thu tiền COD và báo phát để phân biệt việc giao/thu tại người nhận với việc thanh toán tiền thu hộ; không dùng trang này làm căn cứ cho hạn nộp nội bộ 17:00 của dữ liệu giả định.
2. [GS1 – EPCIS Standard, Release 2.0, mục 7.4.1 EPCISEvent](https://ref.gs1.org/standards/epcis/2.0.1/). Tra cứu ý nghĩa `eventTime` và `recordTime` khi phân tích sự kiện đến muộn; bài vận dụng cách tách thời gian nghiệp vụ khỏi thời gian ghi nhận, không yêu cầu triển khai EPCIS hay coi mọi thời điểm nhận của một ứng dụng là `recordTime` chuẩn EPCIS.
3. [GS1 – Global Traceability Standard, Release 2.0](https://ref.gs1.org/standards/global-traceability/). Tra cứu khung truy vết, sự kiện theo dõi trọng yếu và dữ liệu liên kết để rà chuỗi kiện–lần giao–chứng từ; đây là cơ sở thiết kế khả năng truy vết, không phải đặc tả sẵn quy tắc COD, phân bổ tiền hoặc phê duyệt giao một phần của doanh nghiệp.

Các mức COD, mã chứng từ, cách chia tiền, thời hạn và tiêu chí đóng ngoại lệ trong bài là quy tắc tình huống đã công bố, không phải quy định chung được suy từ ba nguồn tham khảo.
