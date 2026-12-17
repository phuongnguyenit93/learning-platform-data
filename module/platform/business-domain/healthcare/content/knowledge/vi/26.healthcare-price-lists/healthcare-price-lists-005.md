# Giá theo số lượng, đơn vị tính và lần sử dụng dịch vụ

> **Trọng tâm bài học:** Xác định đúng lượng nguồn, đơn vị, phạm vi cộng gộp và ranh giới lần sử dụng trước khi áp giá cho một yêu cầu hành chính. **Nguyên tắc cốt lõi:** Mỗi khoản tính phải tái hiện được từ phiên bản quy tắc đã chụp; gửi lại sự kiện hoặc sửa phiên bản đầu ra không tự sinh khoản mới, còn điều chỉnh phải giữ liên kết gốc và cân bằng phần từng bên chịu.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt lượng yêu cầu, lượng xác nhận và lượng tính giá trên hồ sơ, lịch hẹn, lượt, yêu cầu, lần sử dụng và phiên bản đầu ra.
- Tính và giải thích giá tuyến tính, đóng khối, lũy tiến và bậc áp cho toàn bộ lượng trên đơn vị hành chính giả lập.
- Kiểm chứng thứ tự làm tròn dòng, phân bổ phần dư và các đẳng thức đối chiếu trách nhiệm, đã nhận, công nợ, còn phải hoàn.
- Thiết kế quy tắc chống đếm lặp và điều chỉnh có bản chụp phiên bản, bằng chứng nguồn cùng phê duyệt phù hợp.
- Viết tiêu chí nghiệm thu cho hủy sau ghi nhận mô phỏng, sửa đầu ra và truy cập vượt quyền mà không dùng dữ liệu hoặc giao dịch thật.

## 1. Vấn đề nghiệp vụ cần làm rõ

Cùng một chỉ định hoặc yêu cầu dịch vụ có thể chứa nhiều đơn vị được tính giá. Ngược lại, nhiều lần gửi thông điệp về cùng một lần thực hiện không tạo thành nhiều dịch vụ phải trả tiền. Nếu chỉ lấy số dòng trên màn hình hoặc số lần nhấn nút để tính tiền, cơ sở y tế có thể ghi nhận thừa, thiếu hoặc không giải thích được khoản thu.

Bài này phân tích ba câu hỏi khác nhau:

1. **Tính giá trên đại lượng nào?** Ví dụ: một bản sao hồ sơ hành chính, một khối dữ liệu quy ước hay một lần xử lý yêu cầu đã được xác nhận.
2. **Có bao nhiêu đơn vị hoặc lần sử dụng hợp lệ?** Cần phân biệt số lượng yêu cầu, số lượng hoàn thành, số lượng được tính tiền và số lượng bị hủy.
3. **Đơn vị và số lượng đó áp dụng quy tắc giá nào?** Bao gồm chuyển đổi đơn vị, làm tròn, bậc số lượng, phạm vi đếm và phiên bản có hiệu lực.

Toàn bộ mã, lượng dữ liệu, điều kiện ghi nhận, mức giá, tỷ lệ phân bổ và số tiền dưới đây đều là **giả lập để học phân tích nghiệp vụ**. Đơn vị tiền minh họa là **ĐTMP: điểm tiền mô phỏng**, không phải bảng giá thật, quyền lợi bảo hiểm thật hoặc giao dịch thật. Các ví dụ chỉ xử lý hồ sơ, tệp và sự kiện hành chính; không quy đổi sang liều dùng, lượng chuyên môn hay hướng dẫn chẩn đoán, điều trị.

## 2. Phân biệt đối tượng trước khi đếm

| Đối tượng | Câu hỏi nó trả lời | Vì sao không được dùng thay cho số lượng tính giá? |
|---|---|---|
| Hồ sơ người bệnh | Thông tin đang thuộc về người nào? | Một người có thể có nhiều yêu cầu; hai hồ sơ trùng không có nghĩa đã dùng dịch vụ hai lần |
| Lịch hẹn | Dự kiến phục vụ khi nào, tại đâu? | Lịch có thể đổi, trùng hoặc bị hủy trước khi thực hiện |
| Lượt khám | Hoạt động tiếp nhận và vận hành đang thuộc lượt nào? | Một lượt có thể có nhiều yêu cầu; không mặc nhiên mỗi lượt chỉ có một khoản giá |
| Chỉ định/yêu cầu dịch vụ | Được yêu cầu thực hiện việc gì? | Một yêu cầu có thể chưa thực hiện, thực hiện một phần hoặc có nhiều lần sử dụng được phép |
| Lần sử dụng dịch vụ | Một sự kiện thực hiện độc lập nào đã được xác nhận? | Phải có tiêu chí công nhận và mã sự kiện; không lấy số lần gửi trạng thái làm số lần sử dụng |
| Kết quả/đầu ra | Đã bàn giao đầu ra nào, phiên bản nào? | Bổ sung hoặc điều chỉnh phiên bản không tự động tạo lần sử dụng mới |
| Dòng tính giá | Quy tắc giá đã được áp vào đơn vị và số lượng nào? | Đây là kết quả tính toán có nguồn gốc, không phải bằng chứng duy nhất rằng dịch vụ đã diễn ra |

Ví dụ, lịch hẹn `AH-01` bị nhập lặp thành `AH-02`. Sau khi nhân viên kiểm tra, chỉ có một yêu cầu hành chính `YC-01` được xử lý, có lần sử dụng `SD-01`. Số lượng tính theo lần sử dụng là `1`, không phải `2` lịch hẹn. Nếu hệ thống nhận thông báo hoàn thành `SD-01` ba lần do gửi lại, số lượng vẫn là `1`.

Gộp hai hồ sơ người bệnh sau phê duyệt chỉ thay đổi liên kết nhận diện theo dấu vết đã duyệt. Không xóa mã sự kiện gốc, không tạo thêm khoản thu, và không tự động kết luận hai dịch vụ là trùng chỉ vì chúng nay cùng thuộc một người.

## 3. Ba lớp số lượng

### 3.1. Số lượng yêu cầu

Đây là lượng được đề nghị thực hiện. Chẳng hạn, một người yêu cầu ba bản sao của một bộ hồ sơ hành chính. Giá trị này giúp báo giá và dự kiến khối lượng, nhưng chưa đủ để khẳng định ba bản đã được bàn giao.

### 3.2. Số lượng xác nhận thực hiện

Đây là lượng đã thỏa tiêu chí xác nhận của dịch vụ. Với bản sao, quy trình giả lập yêu cầu nhân viên xác nhận số bản đã bàn giao đúng quyền truy cập. Với dịch vụ tính theo lần, hệ thống cần sự kiện hoàn tất có người xác nhận và mã lần sử dụng.

### 3.3. Số lượng tính giá và số lượng còn lại sau điều chỉnh

Số lượng tính giá được suy ra từ lượng hợp lệ và quy tắc đã chọn. Nó có thể khác lượng thực hiện vì dịch vụ tính theo khối, có bậc số lượng hoặc có phần không tính tiền theo quy tắc giả lập.

Không nên dùng một ô `quantity` duy nhất cho mọi ý nghĩa. Cần phân biệt ít nhất:

- `requested_quantity`: số lượng yêu cầu.
- `confirmed_quantity`: số lượng đã xác nhận.
- `billable_quantity`: số lượng dùng để tính giá trong lần ghi nhận.
- `reversed_quantity`: số lượng đã đảo theo chứng từ điều chỉnh.
- `net_billable_quantity`: số lượng tính giá thuần còn hiệu lực.

Các lượng trên chỉ trừ hoặc cộng với nhau khi **cùng đơn vị và cùng ngữ nghĩa**. Không lấy `175 đơn vị dữ liệu` trừ `2 khối tính giá`; không cộng `3 bản sao` với `2 lần sử dụng` thành `5 dịch vụ` để nhân một mức giá chung.

## 4. Đơn vị tính là một phần của quy tắc giá

### 4.1. Mã đơn vị và tên hiển thị

Tên “lần”, “bộ” hoặc “gói” dễ gây hiểu khác nhau. Một đơn vị cần mã và định nghĩa đủ rõ để người tiếp nhận, bộ phận thực hiện và bộ phận viện phí dùng cùng nghĩa.

| Mã giả lập | Tên hiển thị | Định nghĩa trong bài | Đại lượng được phép nhập |
|---|---|---|---|
| `BAN_SAO_BO` | Bản sao bộ hồ sơ hành chính | Một bản sao đầy đủ của bộ hồ sơ đã được phép cung cấp | Số nguyên không âm |
| `LAN_XAC_NHAN` | Lần xử lý yêu cầu xác nhận hành chính | Một yêu cầu độc lập được hoàn tất, chấp nhận và có mã lần sử dụng | Số nguyên không âm, đếm từ sự kiện |
| `KHOI_100_DV` | Khối 100 đơn vị dữ liệu quy ước | Một khối tính giá chứa tối đa 100 đơn vị dữ liệu hành chính giả lập | Số nguyên sau quy đổi theo quy tắc làm tròn lên |
| `KHOI_THAP_PHAN` | Khối quy ước dạng thập phân | Đơn vị dùng trong ví dụ số học riêng tại mục 7 và bài thực hành 3 | Tối đa ba chữ số thập phân |

“Đơn vị dữ liệu quy ước” chỉ là đại lượng học tập trong ví dụ, không phải một chuẩn đo lưu trữ hoặc quy định thu phí thực tế.

Không đồng nhất `BỘ_HỒ_SƠ` với `BAN_SAO_BO`: đối tượng nguồn là một bộ hồ sơ, nhưng có thể tạo ba bản sao được phép. Giá theo bản sao phải áp vào `3 BAN_SAO_BO`, không phải `1 BỘ_HỒ_SƠ`.

### 4.2. Chuyển đổi đơn vị có kiểm soát

Giả sử dịch vụ kết xuất hành chính ghi nhận `175 đơn vị dữ liệu quy ước`, quy tắc tính giá quy định mỗi khối tối đa `100 đơn vị`, phần lẻ được tính thành một khối:

```text
Lượng đầu vào                         = 175 đơn vị dữ liệu quy ước
Kích thước khối                       = 100 đơn vị dữ liệu quy ước/khối
Số khối tính giá                      = ceil(175 / 100) = 2 khối
Giá một khối                          = 18.000 ĐTMP
Thành tiền                            = 2 × 18.000 = 36.000 ĐTMP
```

Điểm cần chốt với nghiệp vụ không chỉ là công thức mà còn là **phạm vi đóng khối**. Nếu cùng một yêu cầu có hai tệp, lần lượt 60 và 115 đơn vị:

- Gộp trong một yêu cầu trước khi đóng khối: `ceil((60 + 115)/100) = 2 khối`.
- Đóng khối riêng từng tệp: `ceil(60/100) + ceil(115/100) = 3 khối`.

Hai cách đều có thể được mô hình hóa, nhưng không được tùy ý đổi giữa chúng. Trong tình huống chính của bài, quy tắc là **cộng lượng của một yêu cầu, sau đó đóng khối một lần**. Không cộng dồn với yêu cầu khác chỉ vì cùng một người hoặc cùng ngày.

Cần lưu cả lượng nguồn, đơn vị nguồn, hệ số/quy tắc chuyển đổi và số lượng sau chuyển đổi. Chỉ lưu kết quả “2” sẽ không giải thích được nó xuất phát từ hai bản sao, hai lần sử dụng hay hai khối dữ liệu.

### 4.3. Phiên bản đơn vị và quy tắc

Nếu phiên bản mới đổi kích thước khối từ 100 sang 120 đơn vị dữ liệu quy ước, yêu cầu cũ không được tự tính lại khi nhân viên mở màn hình. Dòng đã ghi nhận giữ bản chụp quy tắc cũ; yêu cầu mới chọn phiên bản theo mốc hiệu lực được cấu hình.

Mốc chọn giá phải được chốt rõ: lúc chấp nhận yêu cầu, xác nhận thực hiện hay một mốc nghiệp vụ khác. Không tự suy từ thời điểm mở màn hình, gửi lại thông báo hoặc in lại chứng từ. Với ví dụ chính, mốc chọn giá là **thời điểm yêu cầu được chấp nhận**; bản chụp tại mốc đó được dùng xuyên suốt nếu không có điều chỉnh được phê duyệt.

## 5. Giá theo lần sử dụng: đếm sự kiện, không đếm thao tác

Một “lần sử dụng” cần có bốn thành phần:

1. **Điều kiện mở lần:** yêu cầu nào được phép sinh lần sử dụng mới?
2. **Điều kiện công nhận:** trạng thái và bằng chứng nào đủ để tính giá?
3. **Ranh giới độc lập:** vì sao đây là lần mới, không phải gửi lại hoặc sửa đầu ra cũ?
4. **Điều kiện đảo:** hủy hoặc điều chỉnh nào làm mất hiệu lực khoản đã ghi nhận?

Quy tắc giả lập cho `LAN_XAC_NHAN` trong bài:

- Một yêu cầu xác nhận hành chính độc lập sinh tối đa một lần sử dụng được tính giá.
- Lần sử dụng phải có trạng thái `DA_CHAP_NHAN_HOAN_TAT`, người xác nhận và dấu thời gian.
- Hai yêu cầu độc lập, được tiếp nhận hợp lệ trong cùng lượt khám, có thể tạo hai lần sử dụng.
- Gửi lại sự kiện, in lại đầu ra hoặc sửa lỗi phiên bản đầu ra không tạo lần mới.
- Hủy yêu cầu chưa hoàn tất không tạo lần sử dụng được tính giá.
- Nếu cần ghi nhận lần mới vì có yêu cầu thực sự mới, phải có yêu cầu và phê duyệt phù hợp, không chỉ đổi mã để vượt kiểm tra trùng.

Khóa chống ghi nhận lặp có thể được mô tả bằng ngôn ngữ nghiệp vụ:

```text
Mỗi tổ hợp (mã lần sử dụng, loại khoản ghi nhận, phiên bản quy tắc áp dụng)
chỉ được có một ghi nhận ban đầu còn hiệu lực.

Thông báo gửi lại cùng mã lần sử dụng → trả về ghi nhận đã có.
Điều chỉnh → tạo bản ghi điều chỉnh liên kết ghi nhận gốc.
Không sửa mã lần sử dụng để biến lần cũ thành lần mới.
```

Phiên bản quy tắc trong khóa không có nghĩa được thu thêm bằng cách đổi phiên bản. Trước khi tạo bất kỳ ghi nhận ban đầu nào, hệ thống vẫn phải kiểm tra lần sử dụng đó đã có khoản tương ứng hay chưa; đổi giá phải đi qua quy trình điều chỉnh.

Ví dụ, `SD-201` có đầu ra `KQ-HC-201-v1`; nhân viên được phép sửa thành `v2` để sửa tên nhãn tệp. Quan hệ phải là `v2 thay thế v1`, cùng `SD-201`. Số lần sử dụng vẫn là một, kể cả khi cả hai phiên bản còn được lưu cho kiểm tra lịch sử.

## 6. Những cách tính giá theo số lượng cần phân biệt

### 6.1. Giá tuyến tính

```text
Thành tiền trước làm tròn = Số lượng tính giá × Đơn giá của một đơn vị
```

Ví dụ ba bản sao bộ hồ sơ hành chính, giá giả lập `12.500 ĐTMP/bản sao bộ`:

```text
3 × 12.500 = 37.500 ĐTMP
```

Đơn giá chỉ có ý nghĩa khi đi cùng đơn vị. `12.500 ĐTMP/bản sao bộ` không thể áp trực tiếp cho số trang hoặc số tệp.

### 6.2. Giá theo khối

Lượng đầu vào được quy đổi thành số khối trước khi nhân giá. Cần làm rõ dung lượng một khối, phạm vi cộng gộp, xử lý lượng bằng không và phần lẻ. Với lượng bằng không, quy tắc ví dụ tạo `0 khối`; hệ thống không tự áp mức tối thiểu nếu danh mục chưa khai báo.

### 6.3. Giá lũy tiến theo từng bậc

Ví dụ độc lập: đơn vị là bản sao trang hành chính; năm bản sao trang đầu giá `10.000 ĐTMP/đơn vị`, từ đơn vị thứ sáu giá `8.000 ĐTMP/đơn vị`. Với bảy đơn vị:

```text
5 × 10.000 + 2 × 8.000 = 66.000 ĐTMP
```

Bảy đơn vị phải được giải thích là bảy bản sao trang hợp lệ trong **một yêu cầu** theo quy tắc giả lập này. Không dùng bảng này cho ba bản sao bộ ở tình huống chính.

### 6.4. Giá theo bậc áp dụng cho toàn bộ lượng

Một cấu hình khác có thể quy định: lượng từ sáu đơn vị trở lên thì toàn bộ lượng có giá `8.000 ĐTMP/đơn vị`. Khi đó:

```text
7 × 8.000 = 56.000 ĐTMP
```

Đây không phải cách viết khác của lũy tiến. Chênh lệch `10.000 ĐTMP` là hậu quả của hai chính sách khác nhau. Màn hình cấu hình phải hiển thị rõ cách áp bậc; không chỉ ghi “giá từ 8.000 đến 10.000”.

### 6.5. Gói có lượng bao gồm

Nếu một gói đã bao gồm hai bản sao hành chính, cần biết hai bản đó thuộc yêu cầu nào, đã sử dụng bao nhiêu và có cho chuyển giữa các lượt hay không. Không vừa trừ vào lượng bao gồm vừa tạo khoản tính riêng cho cùng một bản sao.

Bài này không đưa gói vào phép đối chiếu chính. Khi thiết kế thật, “phần bao gồm” phải là một quy tắc có nguồn gốc và lịch sử tiêu thụ, không phải giảm số lượng thủ công để khớp tổng tiền.

## 7. Làm tròn lượng khác với làm tròn tiền

Có ba điểm dễ bị trộn:

| Điểm làm tròn | Câu hỏi | Ví dụ giả lập |
|---|---|---|
| Chuẩn hóa lượng nhập | Cho phép nhập chính xác đến đâu? | `KHOI_THAP_PHAN` cho tối đa ba chữ số thập phân; nhập nhiều hơn phải sửa, không tự cắt âm thầm |
| Quy đổi lượng tính giá | Có đóng khối hoặc làm tròn lên không? | 175 đơn vị dữ liệu thành 2 khối theo quy tắc đã nêu |
| Làm tròn thành tiền/phân bổ | Đơn vị tiền nhỏ nhất và thứ tự làm tròn là gì? | Làm tròn nửa lên, đến 1 ĐTMP cho từng dòng trước khi phân bổ |

Ví dụ số học độc lập, không cộng vào tình huống chính:

```text
Số lượng                              = 2,375 KHOI_THAP_PHAN
Đơn giá                               = 9.900 ĐTMP/KHOI_THAP_PHAN
Tích chính xác                        = 23.512,5 ĐTMP
Thành tiền dòng sau làm tròn nửa lên   = 23.513 ĐTMP
Bên chi trả giả lập chịu 40%           = round_half_up(23.513 × 40%)
                                      = 9.405 ĐTMP
Người bệnh chịu phần còn lại          = 23.513 − 9.405 = 14.108 ĐTMP
Tổng phân bổ                          = 9.405 + 14.108 = 23.513 ĐTMP
```

Quy tắc giả lập chọn một bên tính theo tỷ lệ rồi giao phần dư cho bên còn lại để tổng luôn khớp. Không làm tròn độc lập mọi bên rồi bỏ qua sai lệch. Không dùng số thực nhị phân rồi chấp nhận các phần lẻ ngoài dự kiến; kết quả nghiệp vụ cần được tính bằng số thập phân chính xác hoặc biểu diễn tương đương phù hợp.

Nếu điều chỉnh đảo một dòng đã làm tròn, phải đảo theo **số đã ghi nhận** của dòng đó và phần phân bổ gốc. Không tính lại bằng quy tắc mới rồi làm lệch tiền hoàn. Với hủy một phần dòng đóng khối, không mặc nhiên lấy lượng hủy nhân đơn giá: cần xác định số khối còn phải tính theo chính sách điều chỉnh được duyệt, so với số khối gốc để ra phần chênh lệch.

Ví dụ giả lập, nếu quy tắc điều chỉnh cho phép tính lại lượng còn lại trên chính phiên bản cũ: từ 175 xuống 160 đơn vị vẫn là 2 khối, chênh lệch giá bằng 0; từ 175 xuống 90 đơn vị còn 1 khối, chênh lệch là 1 khối. Đây là ví dụ về tác động của quy tắc, không phải quy định hoàn phí chung.

## 8. Mô hình thông tin tối thiểu để giải thích khoản tính giá

Không cần lưu lặp toàn bộ hồ sơ người bệnh trong bảng giá. Cần lưu đủ liên kết và bản chụp để trả lời “vì sao khoản này có số lượng và giá như vậy?”.

| Nhóm | Thông tin cần giữ | Tác dụng |
|---|---|---|
| Nguồn nghiệp vụ | Mã hồ sơ theo quyền truy cập, lượt, yêu cầu, lần sử dụng; mã sự kiện nguồn | Truy ngược khoản giá tới việc thực hiện, chống đếm lặp |
| Lượng gốc | Giá trị, mã đơn vị, người xác nhận, thời điểm và bằng chứng | Giải thích đầu vào thay vì chỉ biết tổng tiền |
| Quy đổi | Phiên bản đơn vị, hệ số/kích thước khối, phạm vi cộng gộp, cách làm tròn lượng | Tái hiện được số lượng tính giá |
| Quy tắc giá | Mã và phiên bản, mốc chọn giá, khoảng hiệu lực, đơn vị giá, bậc giá | Không lấy nhầm phiên bản hoặc nhầm mẫu số đơn giá |
| Kết quả tính | Số lượng tính giá, đơn giá hoặc chi tiết các bậc, tích trước làm tròn, thành tiền | Giải thích số tiền từng dòng |
| Phân bổ | Mã bên chịu, căn cứ phân bổ giả lập, số tiền từng bên và cách xử lý phần dư | Tổng trách nhiệm khớp thành tiền |
| Vòng đời | Trạng thái, khoản gốc, khoản đảo/điều chỉnh, lý do, người đề nghị và phê duyệt | Không mất lịch sử khi hủy hoặc sửa |
| Đầu ra | Mã đầu ra, phiên bản, quan hệ thay thế và lần sử dụng liên quan | Sửa kết quả không bị tính nhầm thành dịch vụ mới |

Ở các mốc thời gian dùng để chọn phiên bản, cần thống nhất múi giờ và cách hiểu đầu/cuối khoảng hiệu lực. Hai phiên bản cùng có hiệu lực cho cùng điều kiện hoặc không có phiên bản phù hợp là ngoại lệ cần xử lý, không phải lý do chọn ngẫu nhiên một giá.

Một dòng tính giá có thể kèm nhiều dòng chi tiết bậc. Khi hiển thị cho người đối chiếu, cần thấy cả lượng nguồn lẫn lượng tính tiền, ví dụ: `175 đơn vị dữ liệu → 2 khối × 18.000`, không chỉ `SL: 2`.

## 9. Luồng xác nhận và điều chỉnh

```mermaid
flowchart TD
    A["Yêu cầu dịch vụ hành chính"] --> B["Kiểm tra quyền và phạm vi yêu cầu"]
    B --> C["Chọn và chụp phiên bản giá tại mốc đã quy định"]
    C --> D["Ghi nhận lượng và sự kiện thực hiện"]
    D --> E{"Đủ điều kiện tính giá?"}
    E -- Chưa đủ --> F["Giữ trạng thái chờ hoặc xử lý ngoại lệ"]
    E -- Đủ --> G["Kiểm tra trùng lần sử dụng và ghi nhận nguồn"]
    G --> H["Quy đổi đơn vị và xác định lượng tính giá"]
    H --> I["Tính dòng và làm tròn theo quy tắc"]
    I --> J["Phân bổ trách nhiệm từng bên"]
    J --> K["Ghi nhận sổ giả lập có dấu vết"]
    K --> L{"Có thay đổi sau ghi nhận?"}
    L -- Sửa đầu ra cùng lần --> M["Lưu phiên bản thay thế, không tự tăng lượng"]
    L -- Hủy hoặc điều chỉnh giá --> N["Phê duyệt và tạo dòng điều chỉnh liên kết gốc"]
    N --> O["Đối chiếu công nợ và khoản hoàn mô phỏng"]
```

Tình huống chính bên dưới có khoản thu trước khi bàn giao đầu ra. Khoản thu trước là một sự kiện tiền độc lập với bằng chứng hoàn tất dịch vụ; thu trước không biến yêu cầu đang chờ thành lần sử dụng đã hoàn tất. Trường hợp được phép ghi nhận khoản phải thu trước khi bàn giao cũng cần trạng thái, quy tắc và khả năng đảo rõ ràng.

## 10. Sản phẩm mẫu: ba nhóm yêu cầu hành chính trong một lượt

### 10.1. Dữ kiện và quy tắc đã thống nhất

Hồ sơ giả lập `NB-HC-026` có lượt `LK-HC-026`. Hai lịch hẹn nhập trùng được kiểm tra và chỉ giữ một lịch hợp lệ. Việc này không tạo thêm yêu cầu, lần sử dụng hoặc khoản thu.

Tại thời điểm các yêu cầu được chấp nhận, bộ quy tắc `BG-HC-v1` có hiệu lực. Mọi số dưới đây dùng phiên bản này; không có thuế, khoản phụ thêm, chiết khấu hay mức tối thiểu nào khác trong tình huống.

| Yêu cầu | Nội dung hành chính giả lập | Căn cứ lượng và giá | Trách nhiệm giả lập |
|---|---|---|---|
| `YC-101` | Cung cấp bản sao bộ hồ sơ đã được phép | Bàn giao 3 bản sao bộ, mỗi bản 12.500 ĐTMP | Người bệnh 100% |
| `YC-201`, `YC-202` | Hai yêu cầu xác nhận hành chính độc lập | Hai lần được chấp nhận hoàn tất: `SD-201`, `SD-202`; mỗi lần 40.000 ĐTMP | Bên bảo hiểm mô phỏng 60%, người bệnh phần còn lại |
| `YC-301` | Kết xuất gói dữ liệu hành chính | Tổng lượng yêu cầu đã xác nhận 175 đơn vị; đóng khối trên toàn yêu cầu, 100 đơn vị/khối; 18.000 ĐTMP/khối | Bên bảo hiểm mô phỏng 50%, người bệnh phần còn lại |

`YC-301` được phép ghi nhận khoản phải thu trước bàn giao theo quy tắc của **riêng tình huống giả lập**. Người bệnh đã nộp phần của mình; đầu ra chưa bàn giao thì yêu cầu bị hủy toàn bộ. Người có thẩm quyền đã duyệt đảo toàn bộ khoản này và hoàn đúng phần người bệnh đã nộp; phần bên bảo hiểm chưa thu được giảm khỏi công nợ. Đây không phải một lần sử dụng hoàn tất.

### 10.2. Ghi nhận ban đầu

| Dòng | Lượng tính giá | Thành tiền | Người bệnh chịu | Bên bảo hiểm mô phỏng chịu |
|---|---:|---:|---:|---:|
| `D-101` cho `YC-101` | 3 bản sao bộ | 37.500 | 37.500 | 0 |
| `D-201` cho `SD-201` | 1 lần | 40.000 | 16.000 | 24.000 |
| `D-202` cho `SD-202` | 1 lần | 40.000 | 16.000 | 24.000 |
| `D-301` cho `YC-301`, trước bàn giao | 2 khối | 36.000 | 18.000 | 18.000 |
| **Tổng ban đầu, ĐTMP** | Không cộng các đơn vị khác nhau | **153.500** | **87.500** | **66.000** |

Không thể nói “tổng số lượng là 7” vì `3 bản sao bộ + 2 lần + 2 khối` không cùng đơn vị. Tổng tiền cộng được vì đều biểu diễn bằng ĐTMP trong cùng tình huống.

### 10.3. Bốn sự kiện kiểm tra không được làm tăng khoản thu

1. **Thông báo hoàn tất `SD-201` gửi lại:** hệ thống trả về liên kết `D-201`; không tạo dòng 40.000 mới.
2. **Đầu ra `KQ-HC-201-v1` được sửa thành `v2`:** lưu người sửa, lý do, thời điểm và quan hệ thay thế; vẫn thuộc `SD-201`, không tăng số lần sử dụng.
3. **Phê duyệt gộp hồ sơ trùng:** giữ mã nguồn và lịch sử liên kết; không nhân đôi `D-101` hoặc `D-201`, cũng không tự xóa hai yêu cầu độc lập `YC-201` và `YC-202`.
4. **Hủy lịch hẹn trùng:** thay đổi lịch, không tạo chứng từ đảo cho dịch vụ hợp lệ đã thực hiện dưới lịch còn lại.

Nếu phát hiện hai mã lần sử dụng khác nhau nhưng bằng chứng cho thấy chỉ một việc thực tế, cần chặn để người phụ trách rà soát. Khóa kỹ thuật theo mã không đủ để giải quyết trùng nghiệp vụ.

### 10.4. Hủy `YC-301` sau khi người bệnh đã nộp phần của mình

Tạo dòng đảo `DC-301` liên kết `D-301`, với lý do và phê duyệt hủy toàn bộ. Không sửa `D-301` từ 36.000 về 0 rồi xóa lịch sử.

| Thành phần | Giá trị điều chỉnh, ĐTMP |
|---|---:|
| Đảo thành tiền của `D-301` | −36.000 |
| Giảm trách nhiệm người bệnh | −18.000 |
| Giảm trách nhiệm bên bảo hiểm mô phỏng | −18.000 |
| Khoản hoàn người bệnh trong sổ mô phỏng | 18.000 |

Hoàn tiền là bản ghi riêng, có trạng thái. Trong phép đối chiếu cuối dưới đây, giả định khoản hoàn đã được ghi nhận hoàn tất trong sổ mô phỏng. Nếu mới có quyết định hoàn mà chưa hoàn, phải thể hiện khoản còn phải hoàn; không được báo tiền thuần như thể tiền đã ra.

### 10.5. Đối chiếu cuối

Sau hủy, các dòng `D-101`, `D-201`, `D-202` còn hiệu lực; `D-301 + DC-301 = 0`.

```text
Giá trị dịch vụ thuần                  = 153.500 − 36.000 = 117.500
Người bệnh phải chịu thuần             = 87.500 − 18.000 = 69.500
Bên bảo hiểm mô phỏng phải chịu thuần  = 66.000 − 18.000 = 48.000
Kiểm tra phân bổ                      = 69.500 + 48.000 = 117.500
```

Giả định sổ mô phỏng ghi nhận người bệnh đã nộp đủ `87.500`, đã nhận hoàn `18.000`; bên bảo hiểm mô phỏng mới thanh toán `30.000` cho các khoản còn hiệu lực:

| Chỉ tiêu | ĐTMP |
|---|---:|
| Tiền người bệnh nộp thuần sau hoàn | 69.500 |
| Tiền bên bảo hiểm mô phỏng đã thanh toán | 30.000 |
| Tổng tiền nhận thuần | 99.500 |
| Công nợ bên bảo hiểm mô phỏng còn lại | 18.000 |
| Tổng tiền nhận thuần cộng công nợ | **117.500** |

Các kiểm tra quan trọng:

- `99.500 + 18.000 = 117.500`, khớp giá trị thuần còn hiệu lực.
- Người bệnh không còn công nợ hoặc khoản phải hoàn trong giả định cuối.
- Không còn công nợ `18.000` của `YC-301`; công nợ `18.000` cuối bảng thuộc **các khoản còn hiệu lực**: `48.000 − 30.000`.
- Tiền đã thanh toán không đồng nghĩa với số bên đó phải chịu. Phải tách trách nhiệm, tiền đã nhận, khoản hoàn và số còn thiếu.

### 10.6. Các quyết định thiết kế và lý do

1. **Lưu cả lượng nguồn lẫn lượng tính giá:** `YC-301` giữ `175 đơn vị → 2 KHOI_100_DV`, phạm vi toàn yêu cầu và bản chụp `BG-HC-v1`. Nhờ đó người đối chiếu tái hiện được `36.000`, không hiểu nhầm hai khối là hai lần hoàn tất.
2. **Tách định danh lần sử dụng khỏi phiên bản đầu ra:** `SD-201` giữ một dòng `D-201`; `KQ-HC-201-v2` thay `v1` nhưng không tạo lần mới. Cách này ngăn gửi lại thông báo, sửa nhãn tệp hoặc gộp hồ sơ làm tăng số lần tính giá.
3. **Tách đảo trách nhiệm khỏi hoàn mô phỏng:** `DC-301` giảm phần người bệnh và bên bảo hiểm mô phỏng ngay khi điều chỉnh hợp lệ; bản ghi hoàn có trạng thái riêng. Vì vậy báo cáo phân biệt được đã duyệt hoàn với đã hoàn, không làm biến mất số còn phải hoàn.
4. **Giữ chứng từ gốc và phân quyền theo công việc:** bản chụp giá, bằng chứng lượng, người đề nghị và người duyệt được lưu với khoản điều chỉnh. Người xác nhận lượng không tự duyệt hoàn; người xem giá chỉ thấy tham chiếu cần thiết, không mặc nhiên đọc nội dung hồ sơ.

### 10.7. Bộ tiêu chí nghiệm thu đầu-cuối

Các bảng ghi nhận, dòng đảo và đối chiếu ở trên là đầu ra mẫu; bảng dưới là quy tắc kiểm chứng đi kèm. Mọi hành vi thu/hoàn trong bảng chỉ là cập nhật **sổ mô phỏng**.

| Mã | Given: đầu vào/trạng thái | When: sự kiện | Then: kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | `YC-101` được phép cung cấp, đã bàn giao 3 `BAN_SAO_BO`, giá chụp 12.500 | Xác nhận ghi nhận hợp lệ | Có một `D-101` bằng 37.500; người bệnh chịu 37.500; không đổi thành tính theo số trang |
| AC-02 | `SD-201` đã có `D-201` bằng 40.000 | Nhận lại thông báo hoàn tất cùng nguồn hoặc mở lại bằng bản giá mới | Trả tham chiếu dòng đã có; không tạo dòng ban đầu thứ hai và không tự tính lại theo phiên bản mới |
| AC-03 | `KQ-HC-201-v1` thuộc `SD-201` | Người có quyền sửa nhãn thành `v2` | Giữ `v1`, lưu quan hệ thay thế, lý do, người và thời điểm; số lần và thành tiền không tăng |
| AC-04 | `YC-301` được phép ghi nhận trước bàn giao, lượng 175, quy tắc toàn yêu cầu | Tạo ghi nhận ban đầu | Lưu 2 khối, dòng 36.000, chia 18.000/18.000 và trạng thái chưa bàn giao; không tạo lần sử dụng đã hoàn tất |
| AC-05 | `D-301` còn hiệu lực, người bệnh đã nộp 18.000, bên bảo hiểm chưa nộp khoản này | Người đủ thẩm quyền duyệt hủy toàn bộ | Tạo `DC-301 = −36.000`, giảm mỗi bên 18.000; lập khoản phải hoàn 18.000; chưa gắn trạng thái đã hoàn khi chưa có bản ghi hoàn tất |
| AC-06 | Đã ghi nhận hoàn mô phỏng 18.000; người bệnh đã nộp 87.500; bên bảo hiểm đã nộp 30.000 | Chốt đối chiếu | Giá trị thuần 117.500 = tiền nhận thuần 99.500 + công nợ 18.000; công nợ chỉ thuộc các dòng còn hiệu lực |
| AC-07 | Hai phiên bản giá cùng khớp điều kiện tại mốc chọn giá | Đề nghị tạo dòng mới | Giữ yêu cầu chờ xử lý cấu hình, nêu hai phiên bản xung đột và không ghi nhận giá ngẫu nhiên; sau xử lý phải kiểm tra lại chống lặp |
| AC-08 | Nhân viên tiếp nhận chỉ được xem giá và mã tham chiếu | Thử duyệt hoàn hoặc tải nội dung bộ hồ sơ | Từ chối thao tác ngoài quyền, ghi sự kiện kiểm tra truy cập; không đổi dòng giá hay để lộ nội dung hồ sơ |

## 11. Quyền truy cập và phê duyệt

| Vai trò giả lập | Có thể làm trong phạm vi được giao | Không mặc nhiên được làm |
|---|---|---|
| Nhân viên tiếp nhận | Lập yêu cầu, xem đơn vị và giá được phép công bố | Đổi phiên bản giá, xác nhận thay bộ phận thực hiện |
| Bộ phận thực hiện hành chính | Xác nhận lượng, lần sử dụng, đầu ra và lý do sửa | Tự phê duyệt hoàn hoặc tự sửa trách nhiệm chi trả |
| Bộ phận quản lý danh mục giá | Đề xuất quy tắc, đơn vị, bậc lượng và mốc hiệu lực | Sửa ngầm bản chụp giá của khoản đã ghi nhận |
| Người phê duyệt được phân quyền | Duyệt thay đổi quy tắc hoặc điều chỉnh trong thẩm quyền | Bỏ dấu vết, duyệt ngoài phạm vi được giao |
| Thu ngân giả lập | Xem khoản cần thu/hoàn đã được duyệt và ghi nhận mô phỏng | Tự thay lượng hoàn tất để giảm hoặc tăng tiền |
| Bộ phận đối chiếu bảo hiểm mô phỏng | Xem căn cứ và phần trách nhiệm cần đối chiếu | Xem toàn bộ hồ sơ ngoài phạm vi cần thiết hoặc sửa đầu ra |
| Kiểm tra nội bộ | Xem lịch sử, nguồn tính và phê duyệt theo quyền | Thay đổi chứng từ gốc để làm khớp báo cáo |

Quyền xem bảng giá không đồng nghĩa quyền xem nội dung hồ sơ hoặc tải bản sao. Màn hình tính giá ưu tiên mã tham chiếu và thông tin hành chính cần thiết, không kéo nội dung chuyên môn vào chỉ để giải thích số lượng. Mọi thay đổi lượng, đơn vị, giá, bên chịu và khoản đảo cần giữ giá trị trước/sau, lý do, người thực hiện, người duyệt nếu cần và thời điểm.

## 12. Ngoại lệ cần thiết kế trước

| Ngoại lệ | Rủi ro | Cách xử lý nghiệp vụ trong mô hình |
|---|---|---|
| Nhập `1,5 lần` cho đơn vị chỉ nhận số nguyên | Thu tiền cho một phần lần chưa được định nghĩa | Từ chối và yêu cầu chọn đúng dịch vụ/đơn vị; không tự làm tròn thành 2 |
| Nhập lượng âm ở yêu cầu mới | Dùng số âm thay cho thủ tục hủy | Chặn; lượng đảo chỉ xuất hiện trên bản ghi điều chỉnh liên kết gốc |
| Giá theo bộ nhưng nhập số trang | Nhân sai đơn vị | Chặn cặp đơn vị không tương thích, không đoán hệ số |
| Hai phiên bản giá cùng khớp | Kết quả thay đổi tùy màn hình | Đưa vào ngoại lệ cấu hình, không ghi nhận giá ngẫu nhiên |
| Thiếu lượng đã xác nhận | Lấy lượng yêu cầu thay lượng thực hiện | Giữ chờ, trừ trường hợp quy tắc đã cho phép ghi nhận trước với trạng thái riêng |
| Lượng thực hiện lớn hơn lượng được duyệt | Phần vượt chưa được chấp nhận | Yêu cầu bổ sung xác nhận/phê duyệt; không tự tính thêm |
| Gửi lại sự kiện hoàn tất | Tăng số lần sử dụng giả | Nhận diện mã nguồn và trả lại kết quả đã ghi nhận |
| Sửa đầu ra sau hoàn tất | Tạo thêm khoản thu chỉ vì có phiên bản mới | Giữ quan hệ phiên bản, không tự tăng lượng |
| Hoàn trùng cùng một khoản | Tiền hoàn vượt phần đã nộp | Kiểm tra các khoản hoàn trước, số còn được hoàn và mã xử lý lặp |
| Hủy sau khi một bên đã thanh toán | Chỉ giảm công nợ dù tiền đã nhận | Tách điều chỉnh trách nhiệm với hoàn/đối trừ theo quy tắc được duyệt, giữ trạng thái chờ khi chưa xử lý |

Nếu người vận hành không giải thích được lượng nguồn, đơn vị hoặc lần sử dụng, việc sửa số tiền bằng tay không giải quyết nguyên nhân. Cần sửa đúng dữ liệu nguồn hoặc tạo điều chỉnh được phê duyệt, rồi tái đối chiếu các bên.

## Lỗi thường gặp và cách sửa

| Lỗi/biểu hiện sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng số lịch hẹn hoặc số thông báo hoàn tất làm số lần tính giá | Nhầm lịch dự kiến và thông điệp kỹ thuật với lần sử dụng; một lần bị tính nhiều lần | Sai: hai thông báo `SD-A` thành hai lần. Đúng: cùng nguồn trả cùng dòng, chỉ yêu cầu độc lập có bằng chứng hoàn tất mới được xét lần mới |
| Nhập số trang vào giá theo bản sao bộ | Chỉ so tên hiển thị, không kiểm mã đơn vị; nhân đúng số nhưng sai đại lượng | Khóa cặp dịch vụ/đơn vị; giữ lượng và đơn vị nguồn, chỉ quy đổi khi có hệ số được duyệt, không tự đoán số trang của một bộ |
| Đóng khối từng tệp dù quy tắc là toàn yêu cầu | Không lưu phạm vi cộng gộp; hai tệp 60 và 115 bị tính 3 thay vì 2 khối | Cộng 175 trong đúng một yêu cầu rồi `ceil(175/100) = 2`; hiển thị phạm vi trên bản chụp và kiểm thử tách/gộp tệp |
| Dùng giá bậc cuối cho toàn lượng trong cấu hình lũy tiến | Không phân biệt hai chính sách; bảy đơn vị bị tính 56.000 thay vì 66.000 | Lưu loại bậc; lũy tiến phải hiển thị `5 × 10.000 + 2 × 8.000`; kiểm tra cả hai phía ngưỡng và đúng tại ngưỡng |
| Làm tròn độc lập mọi phần chi trả | Không chỉ định bên nhận phần dư; tổng phân bổ có thể lệch dòng | Làm tròn dòng trước; tính bên tỷ lệ theo quy tắc rồi lấy bên còn lại bằng hiệu, kiểm tra tổng đúng từng ĐTMP |
| Đổi bản giá hiện hành rồi tính lại khoản cũ hoặc đảo theo giá mới | Thiếu bản chụp tại mốc nghiệp vụ; mở lại màn hình làm đổi trách nhiệm và khoản hoàn | Giữ phiên bản cũ, lượng và kết quả đã ghi; điều chỉnh toàn phần đảo đúng số gốc; một phần dùng quy tắc điều chỉnh đã duyệt và liên kết gốc |
| Đánh dấu đã hoàn ngay khi duyệt hủy | Gộp điều chỉnh trách nhiệm với sự kiện hoàn; báo cáo thiếu khoản phải hoàn | Tách trạng thái hủy, dòng đảo, khoản phải hoàn và bản ghi hoàn tất; khi chưa hoàn dùng `tiền đang giữ + công nợ − phải hoàn = giá trị thuần` |

## Bài thực hành

Năm bài độc lập; mọi lượng và tỷ lệ đều giả lập, mọi giá và giá trị tiền dùng ĐTMP. Không cộng tiền giữa các bài hoặc ghép chúng vào sổ của sản phẩm mẫu.

### Bài 1. Ranh giới đóng khối

Một yêu cầu có hai tệp hành chính, lượng lần lượt 40 và 70 đơn vị dữ liệu quy ước. Giá `18.000 ĐTMP/khối 100 đơn vị`, phần lẻ tính lên một khối. Hãy so sánh đóng khối trên toàn yêu cầu với đóng khối từng tệp, nêu vì sao phải cấu hình phạm vi đếm.

### Bài 2. Đếm lần sử dụng

Một yêu cầu được hoàn tất dưới mã `SD-A`. Thông báo hoàn tất đến hai lần. Đầu ra được sửa từ `v1` thành `v2`. Một yêu cầu độc lập khác hoàn tất dưới mã `SD-B`. Giá giả lập `40.000 ĐTMP/lần`. Hãy xác định số lần được tính và các liên kết cần lưu để giải thích kết quả.

### Bài 3. Bậc giá và làm tròn

Có hai phép tính riêng, không cộng kết quả: (a) một yêu cầu 7 bản sao trang hành chính, 5 bản đầu giá 10.000/đơn vị, từ bản thứ 6 giá 8.000/đơn vị theo **lũy tiến**; (b) lượng 2,375 `KHOI_THAP_PHAN`, giá 9.900/đơn vị, làm tròn nửa lên đến 1 ĐTMP trên dòng, sau đó bên chi trả mô phỏng chịu 40% làm tròn nửa lên, người bệnh phần dư. Hãy lập chi tiết từng bậc ở (a), thành tiền dòng và hai phần chịu ở (b), kèm đẳng thức kiểm tra.

### Bài 4. Đối chiếu khi chưa hoàn xong

Một sổ mô phỏng độc lập có tổng ban đầu 153.500, người bệnh chịu 87.500 và bên bảo hiểm mô phỏng chịu 66.000. Đã duyệt đảo 36.000, giảm trách nhiệm mỗi bên 18.000. Người bệnh đã nộp 87.500; khoản hoàn 18.000 đã duyệt nhưng **chưa thực hiện**. Bên bảo hiểm mới nộp 30.000 cho các khoản còn hiệu lực. Hãy xuất bảng giá trị thuần, trách nhiệm từng bên, tiền đang giữ, khoản phải hoàn và công nợ; viết đẳng thức cân bằng, tránh báo đã hoàn.

### Bài 5. Thiết kế biên điều chỉnh và quyền truy cập

Yêu cầu hành chính `YC-X` đã ghi dòng `D-X`: lượng 175 đơn vị quy ước, toàn yêu cầu, 100 đơn vị/khối, 18.000 ĐTMP/khối, 2 khối; người bệnh chịu 100% và đã nộp đủ 36.000 trong sổ mô phỏng. Bản chụp `BG-X-v1` cho phép điều chỉnh theo số khối còn lại. Sau đó `v2` đổi thành 120 đơn vị/khối, 20.000/khối. Nhân viên có quyền đề nghị nhưng không có quyền duyệt yêu cầu giảm lượng còn 90; nếu được duyệt hợp lệ thì khoản hoàn vẫn ở trạng thái chờ. Thông báo điều chỉnh có thể đến hai lần.

Hãy xác định phiên bản tính, số khối còn lại, chênh lệch và khoản phải hoàn sau phê duyệt. Viết ít nhất 4 tiêu chí Given–When–Then phủ: chưa đủ quyền duyệt, điều chỉnh hợp lệ, gửi lại sự kiện và bản chụp giá; nêu tối thiểu 5 thông tin cần giữ để kiểm tra lịch sử.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** Gộp toàn yêu cầu cho `ceil(110/100) = 2 khối`, thành `36.000`; theo từng tệp cho `ceil(40/100) + ceil(70/100) = 2 khối`, cũng `36.000`. Kết quả trùng ở dữ kiện này không chứng minh hai quy tắc tương đương. Cặp 60 và 115 sẽ cho lần lượt 2 và 3 khối. Phạm vi đếm phải được cấu hình và chụp để kết quả không phụ thuộc cách chia tệp.
2. **Bài 2:** Hai lần độc lập `SD-A` và `SD-B`, tổng `80.000`. Hai thông báo của `SD-A` cùng liên kết một ghi nhận; `v2` thay `v1` và vẫn thuộc `SD-A`. Giữ yêu cầu nguồn, mã lần sử dụng, sự kiện nguồn, trạng thái/bằng chứng hoàn tất, dòng giá và quan hệ phiên bản. Chúng chứng minh hai lần nghiệp vụ thay vì bốn sự kiện hiển thị.
3. **Bài 3:** (a) `5 × 10.000 + 2 × 8.000 = 66.000`; không áp 8.000 cho cả bảy bản vì đề quy định lũy tiến. (b) `2,375 × 9.900 = 23.512,5 → 23.513`; bên chi trả chịu `round_half_up(23.513 × 40%) = 9.405`, người bệnh chịu `23.513 − 9.405 = 14.108`. Kiểm tra `9.405 + 14.108 = 23.513`; phần dư được gán sau khi đã làm tròn dòng nên tổng khớp.
4. **Bài 4:** Giá trị thuần `153.500 − 36.000 = 117.500`; người bệnh chịu `69.500`, bên bảo hiểm chịu `48.000`. Tiền đang giữ `87.500 + 30.000 = 117.500`; khoản phải hoàn người bệnh `18.000`; công nợ bên bảo hiểm `48.000 − 30.000 = 18.000`. Đẳng thức: `117.500 tiền đang giữ + 18.000 công nợ − 18.000 phải hoàn = 117.500 giá trị thuần`. Không ghi tiền nhận thuần `99.500` khi khoản hoàn chưa diễn ra; giá trị trách nhiệm đã giảm nhưng trạng thái tiền chưa đổi.
5. **Bài 5:** Dùng `BG-X-v1`: còn `ceil(90/100) = 1 khối`, giá trị còn `18.000`; dòng điều chỉnh `−18.000`, giảm trách nhiệm người bệnh `18.000`, khoản phải hoàn `18.000` ở trạng thái chờ. Không lấy `1 × 20.000` của `v2` để tính lại. Tiêu chí mẫu:
   - Given người đề nghị không có quyền duyệt, When thử tự duyệt, Then từ chối và không tạo dòng điều chỉnh hoặc bản ghi hoàn.
   - Given đã có phê duyệt hợp lệ theo `v1`, When giảm còn 90, Then tạo một dòng `−18.000` liên kết `D-X`, giữ dòng gốc và lập khoản phải hoàn chờ 18.000.
   - Given sự kiện điều chỉnh đó đã xử lý, When nhận lại cùng mã nguồn, Then trả tham chiếu dòng điều chỉnh cũ, không nhân đôi khoản phải hoàn.
   - Given `v2` đã có hiệu lực cho yêu cầu mới, When mở lại `D-X`, Then vẫn giải thích theo bản chụp `v1`, hiển thị cả 175 đơn vị gốc và 90 đơn vị còn lại được duyệt.
   - Lịch sử giữ mã yêu cầu/lần nguồn, mã dòng gốc, phiên bản và quy tắc cũ, lượng trước/sau cùng đơn vị, lý do, người đề nghị, người duyệt và dấu thời gian, mã sự kiện chống lặp, dòng điều chỉnh, trạng thái khoản phải hoàn. Các liên kết này giải thích số tính được mà không sửa đè bản gốc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lượng yêu cầu chưa mặc nhiên là lượng được tính giá? Trường hợp ghi nhận trước cần làm rõ điều gì?
2. Một màn hình chỉ ghi `SL = 2` còn thiếu những gì để kiểm tra khoản giá?
3. Tại sao lũy tiến và bậc áp cho toàn bộ lượng có thể khác kết quả dù cùng các ngưỡng và đơn giá?
4. Vì sao làm tròn lượng, dòng tiền mô phỏng và phân bổ trách nhiệm phải được mô tả riêng?
5. Gộp hai hồ sơ trùng đã duyệt có đủ căn cứ xóa một trong hai lần sử dụng không? Sửa phiên bản đầu ra có tự sinh lần mới không?
6. Người được xem bảng giá có đương nhiên được đọc nội dung hồ sơ và tự duyệt hoàn không? Cần kiểm tra gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Lượng yêu cầu mới thể hiện dự kiến; cần bằng chứng xác nhận và điều kiện được tính giá. Nếu mô hình cho ghi nhận trước thì phải chỉ rõ quy tắc cho phép, trạng thái chưa hoàn tất, căn cứ lượng cùng cơ chế đảo; không dùng khoản đã nộp làm bằng chứng hoàn thành.
2. **Câu 2:** Thiếu đại lượng/đơn vị, lượng nguồn, quy tắc quy đổi, phạm vi cộng gộp, phiên bản có hiệu lực và liên kết yêu cầu/lần sử dụng. Hai bản sao, hai lần và hai khối có cách tính khác nhau nên riêng số 2 không giải thích được khoản giá.
3. **Câu 3:** Lũy tiến chỉ dùng giá thấp hơn cho phần lượng trong bậc sau; bậc toàn lượng dùng giá của bậc đạt được cho toàn bộ lượng. Vì khác phạm vi áp giá, cùng lượng có thể ra 66.000 hoặc 56.000 trong ví dụ bảy đơn vị.
4. **Câu 4:** Làm tròn lượng thay đổi số đơn vị được tính; làm tròn dòng quyết định giá trị mô phỏng; phân bổ chia giá trị đó cho các bên. Đổi thứ tự hoặc làm tròn mọi bên độc lập có thể gây chênh lệch, nên cần quy tắc thứ tự và bên nhận phần dư.
5. **Câu 5:** Không. Gộp hồ sơ chỉ đổi liên kết nhận diện có dấu vết; hai yêu cầu độc lập vẫn có thể hợp lệ. Sửa đầu ra cùng lần cũng không sinh lần mới. Phải rà soát bằng chứng nguồn trước khi kết luận trùng nghiệp vụ, giữ phê duyệt và quan hệ phiên bản thay vì tự xóa khoản.
6. **Câu 6:** Không. Quyền xem giá, quyền xem/cấp bản sao nội dung và quyền phê duyệt điều chỉnh là các phạm vi riêng. Phải kiểm tra vai trò, đối tượng/phạm vi được phép, giới hạn thẩm quyền và ghi dấu vết thao tác; màn hình giá chỉ dùng tham chiếu hành chính cần thiết.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi dịch vụ có đại lượng, mã đơn vị, miền nhập và ranh giới lần sử dụng rõ ràng; không đếm lịch hoặc số thông báo thay lần hoàn tất.
- [ ] Lượng yêu cầu, lượng xác nhận, lượng tính giá và lượng đảo có ý nghĩa riêng; không cộng các đơn vị khác nhau.
- [ ] Quy đổi lưu lượng/đơn vị nguồn, kích thước khối và phạm vi cộng gộp; kiểm thử lượng 0, đúng ngưỡng và vượt ngưỡng.
- [ ] Loại giá tuyến tính, đóng khối, lũy tiến hoặc bậc toàn lượng được nêu rõ; mỗi bậc tính tái hiện được.
- [ ] Mốc chọn giá, múi giờ, khoảng hiệu lực và bản chụp được lưu; không chọn tùy ý khi thiếu hoặc chồng phiên bản.
- [ ] Thứ tự làm tròn và bên nhận phần dư được kiểm chứng bằng `tổng phân bổ = thành tiền dòng`.
- [ ] Gửi lại sự kiện, mở lại bằng bản giá mới và sửa đầu ra cùng lần đều không tạo khoản ban đầu thứ hai.
- [ ] Hủy toàn phần đảo đúng số đã ghi; hủy một phần kiểm tra lại khối theo chính sách được duyệt, giữ dòng gốc và phê duyệt.
- [ ] Trách nhiệm, tiền đang giữ/đã nhận, công nợ và khoản phải hoàn có cột và trạng thái riêng; đối chiếu đúng cả khi chưa hoàn.
- [ ] Gộp hồ sơ, hủy lịch trùng và sửa đầu ra giữ nguồn gốc, không nhân đôi hoặc tự xóa các lần sử dụng độc lập.
- [ ] Quyền xác nhận lượng, quản lý giá, xem nội dung và duyệt hoàn được kiểm tra riêng; bài chỉ dùng dữ liệu hành chính, đơn vị và sổ mô phỏng, không hướng dẫn chuyên môn hay giao dịch thật.

## Kết luận

Giá theo số lượng không chỉ là phép nhân. Cần xác định đại lượng được tính, đơn vị tương thích, phạm vi cộng gộp, ranh giới lần sử dụng, cách làm tròn và bản chụp quy tắc. Khi điều chỉnh, phải giữ liên kết gốc và phân biệt giá trị dịch vụ, trách nhiệm từng bên với tiền đã nhận hoặc còn phải hoàn. Làm rõ những điểm này giúp đối chiếu được khoản giá mà không đánh đồng hồ sơ, lịch hẹn, lượt khám, yêu cầu và phiên bản kết quả.

## Tài liệu tham khảo

Các nguồn dưới dùng để tra mô hình dữ liệu nghiệp vụ, không phải bảng giá hoặc quy định chi trả. Các mã đơn vị nội bộ, ĐTMP, tỷ lệ, bậc giá, quy tắc làm tròn và hoàn trong bài là thiết kế giả lập; không tuyên bố đây là triển khai FHIR hoàn chỉnh hay quy tắc do HL7 bắt buộc.

1. [HL7 FHIR R4 4.0.1 – ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): Tra phạm vi, ranh giới của dữ liệu khoản tính với giao dịch tài chính, lượng thực hiện và liên kết ngữ cảnh; hỗ trợ phân biệt sự kiện nguồn với khoản đã thu.
2. [HL7 FHIR R4 4.0.1 – ChargeItemDefinition](https://hl7.org/fhir/R4/chargeitemdefinition.html): Tra quy tắc giá, điều kiện áp dụng, phiên bản và `effectivePeriod`; dùng làm điểm tham chiếu khi thiết kế bản chụp và giải thích giá theo lượng.
3. [HL7 FHIR R4 4.0.1 – Quantity](https://hl7.org/fhir/R4/datatypes.html#Quantity): Tra `value`, `unit`, `system`, `code` và ý nghĩa độ chính xác; hỗ trợ phân biệt giá trị số với mã đơn vị. Các mã `BAN_SAO_BO`, `KHOI_100_DV` trong bài là mã giả lập nội bộ, không được gắn nhãn là mã UCUM chuẩn.
