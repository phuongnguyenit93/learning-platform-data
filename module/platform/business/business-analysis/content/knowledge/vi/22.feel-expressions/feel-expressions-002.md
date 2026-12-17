# Sử dụng số, chuỗi, boolean, ngày giờ và khoảng thời gian

FEEL — Friendly Enough Expression Language — giúp diễn đạt logic quyết định bằng giá trị, phép toán và hàm. Trước khi viết một biểu thức dài, BA cần đọc đúng kiểu của từng giá trị. Số `20000000` khác chuỗi `"20000000"`; Boolean `false` khác chuỗi `"false"`; mốc 09:20 khác khoảng chờ 20 phút.

Nhầm kiểu hoặc đơn vị có thể làm một biểu thức trông hợp lý nhưng trả lời sai câu hỏi nghiệp vụ. Bài học tập trung vào các giá trị nền tảng và cách dùng chúng trong kiểm tra tiền, trạng thái chứng từ, lựa chọn cấp và đo chờ. Các ví dụ là dữ liệu giả lập, chưa phải file DMN hay cấu hình của một hệ thống thực tế.

## 1. Đọc một giá trị theo kiểu và ý nghĩa

| Nhóm | Ví dụ FEEL | Ý nghĩa |
|---|---|---|
| Số | `20000000`, `1.5`, `-1` | Giá trị để tính hoặc so sánh số |
| Chuỗi | `"HEAD"`, `"PH-001"` | Mã hoặc nội dung văn bản |
| Boolean | `true`, `false` | Kết quả đúng/sai đã xác định |
| Ngày | `date("2026-12-15")` | Ngày lịch, không có giờ |
| Giờ | `time("09:20:00")` | Giờ trong ngày, không tự mang ngày |
| Ngày giờ | `date and time("2026-12-15T09:20:00+07:00")` | Một mốc ngày và giờ có offset được nêu rõ |
| Khoảng ngày/giờ | `duration("PT20M")` | Khoảng 20 phút |
| Khoảng năm/tháng | `duration("P1M")` | Một tháng theo lịch |
| Không có giá trị | `null` | Không tự đồng nghĩa 0, false hoặc chuỗi rỗng |

FEEL phân biệt các kiểu số, chuỗi, Boolean và các kiểu thời gian. Các hàm dựng thời gian giúp tạo giá trị có kiểu từ biểu diễn văn bản. [Tài liệu kiểu dữ liệu FEEL](https://docs.camunda.io/docs/8.9/components/modeler/feel/language-guide/feel-data-types/).

Kiểu kỹ thuật chưa đủ để biết giá trị được dùng thế nào. Số 0 không hợp lệ cho tiền trong tình huống bài học nhưng có thể là chờ hợp lệ nếu người nhận bắt đầu ngay khi phân công. Một chuỗi hợp lệ về cú pháp cũng chưa chắc là mã trạng thái được phép.

Các ví dụ dùng tên biến như `amountVnd`, `documentStatus`, `assignedAt`. Giả định các biến đã được cung cấp trong ngữ cảnh đánh giá với nghĩa được mô tả. Bài không tự tạo biến quy trình, không thực hiện hành động phân công hoặc ghi dữ liệu chỉ bằng một biểu thức.

## 2. Giữ căn cứ nghiệp vụ trước khi dùng biểu thức

Tình huống giả lập được cung cấp:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay, người dùng cụ thể hoặc tiêu chí chấp thuận cuối cùng. Biểu thức FEEL không được tự bổ sung những chính sách đó.

Cần giữ hai ranh giới:

- Biểu thức kiểm tra/tính kết quả không tự thực hiện công việc tiếp theo.
- Logic chọn cấp chỉ có ý nghĩa sau khi tiền hợp lệ và chứng từ đủ, không được tính trước cho nhánh thiếu rồi coi là chưa phân công.

BPMN hoặc cách tổ chức thực hiện phải bảo đảm thứ tự kiểm tra tiền, chứng từ và gọi quyết định cấp. Vị trí các biểu thức trong tài liệu không tự bảo đảm thứ tự công việc của hệ thống.

## 3. Số: viết đúng literal và giữ đơn vị

Trong mã FEEL của bài, số không có dấu phân nhóm hàng nghìn. Dấu chấm dùng cho phần thập phân:

```feel
20000000
1.5
-1
```

Trong văn bản tiếng Việt có thể trình bày 20.000.000 đồng hoặc 1,5 đồng, nhưng không chép cách phân nhóm/biểu diễn đó nguyên xi vào mã rồi coi là cùng cú pháp. `"20.000.000"` là chuỗi; muốn chấp nhận nó cần quy tắc đọc định dạng được xác nhận.

Các phép toán số cơ bản:

| Biểu thức FEEL | Kết quả | Cách đọc |
|---|---:|---|
| `300000 + 200000` | 500000 | Tổng hai giá trị cùng đơn vị |
| `900000 - 500000` | 400000 | Hiệu hai giá trị cùng đơn vị |
| `4 * 20` | 80 | Tích, cần biết ý nghĩa các thừa số |
| `1 / 4 * 100` | 25 | Tỷ lệ phần trăm khi tử/mẫu đã đúng |
| `(10 + 20 + 30) / 3` | 20 | Trung bình ba số phút trong cùng nhóm |

Một phép cộng không tự biết tiền đã thực hiện thành công hay bản tin bị gửi lại. Một phép chia không tự chọn mẫu số đúng. BA phải xác định tập dữ liệu và ý nghĩa trước khi áp dụng phép toán.

Đơn vị cũng phải rõ. Nếu bên gửi dùng 20 với nghĩa 20 triệu còn biểu thức so với 20000000 đồng, kiểu số vẫn đúng nhưng kết luận có thể sai. Tên `amountVnd` nhắc đơn vị đồng trong ví dụ, không thay phần định nghĩa dữ liệu.

## 4. Kiểm tra số nguyên dương bằng số và Boolean

Giả định `amountVnd` đã là giá trị số, có thể kiểm tra:

```feel
amountVnd > 0 and floor(amountVnd) = amountVnd
```

`floor` làm tròn xuống; so với chính giá trị giúp kiểm tra phần nguyên khi đầu vào là số. [Hàm số học FEEL](https://docs.camunda.io/docs/components/modeler/feel/builtin-functions/feel-built-in-functions-numeric/).

| `amountVnd` là giá trị số | Kết quả điều kiện |
|---:|---|
| 0 | false |
| -1 | false |
| 1.5 | false |
| 19999999 | true |
| 20000000 | true |
| 20000000.5 | false |
| 20000000.0 | true |

Giá trị `20000000.0` vẫn nguyên về giá trị. Điều kiện nguyên không tự là quy tắc cấm mọi ký tự dấu chấm trong màn hình nhập. Định dạng nhập/chuyển đổi cần được đặc tả riêng.

Nếu cần một kiểm tra đầu vào đã được cung cấp nhưng có thể khác kiểu, một biểu thức minh họa là:

```feel
if amountVnd instance of number
then amountVnd > 0 and floor(amountVnd) = amountVnd
else false
```

Ví dụ này trả false cho kiểu khác số, gồm một giá trị `null` đã được cung cấp. Trong hồ sơ đối soát, nên giữ lý do không đạt: số không dương, không nguyên hay chưa có dữ liệu đúng kiểu. Một Boolean false duy nhất chưa đủ giải thích nguyên nhân.

Không dùng `floor(amountVnd)` làm số tiền thay thế để cho lượt có phần lẻ đi tiếp. Kiểm tra có nguyên khác với tự sửa giá trị bằng làm tròn. Bài không cung cấp quyền hoặc quy tắc làm tròn tiền sai.

## 5. Chuỗi: phân biệt giá trị văn bản với tên biến

Chuỗi dùng dấu nháy kép:

```feel
"COMPLETE"
"MISSING"
"UNVERIFIED"
```

Các mã này được đề xuất riêng cho ví dụ:

| Mã chuỗi | Ý nghĩa |
|---|---|
| `"COMPLETE"` | Đã xác minh đủ chứng từ theo danh mục áp dụng |
| `"MISSING"` | Đã xác minh thiếu chứng từ |
| `"UNVERIFIED"` | Chưa đủ căn cứ kết luận đủ hay thiếu |
| `"HEAD"` | Cấp yêu cầu là trưởng bộ phận |
| `"DIRECTOR"` | Cấp yêu cầu là giám đốc |

`documentStatus` là tên biến; `"documentStatus"` là chuỗi chứa tên đó. Hai cách không lấy cùng một giá trị. `true` là Boolean còn `"true"` là chuỗi; 20000000 là số còn `"20000000"` là chuỗi.

Kiểm tra mã theo hợp đồng minh họa:

```feel
documentStatus = "COMPLETE"
```

Không tự coi `"complete"`, `"COMPLETE "` và `"COMPLETE"` là cùng mã. Nếu cần chuẩn hóa hoa/thường/khoảng trắng, phải có ánh xạ được xác nhận và giữ khả năng đối soát, không âm thầm biến mọi mã lạ thành một mã hợp lệ.

Có thể nối các chuỗi khi mục đích là tạo nhãn:

```feel
"Phiếu " + submissionId
```

Giả định `submissionId` là chuỗi `"PH-001"`, kết quả là `"Phiếu PH-001"`. Đây là nhãn trình bày, chưa phải một khóa nghiệp vụ mới hoặc hành động gửi thông báo.

Đừng so tiền bằng chuỗi hoặc tự dùng nhãn làm dữ liệu quyết định. Cần chuyển đổi có căn cứ trước khi tính số; ngược lại, định dạng một số thành chuỗi để hiển thị không làm nó trở thành kết quả phân cấp.

## 6. Boolean và kết quả chưa xác định

FEEL dùng `true`, `false`, các toán tử `and`, `or` và hàm `not(...)`. So sánh bằng dùng một dấu `=` trong biểu thức; đó không phải lệnh gán giá trị.

```feel
20000000 >= 20000000
```

Kết quả true.

```feel
not(true)
```

Kết quả false.

Khi có `null`, biểu thức logic có thể chưa xác định. Một số ví dụ:

| Biểu thức | Kết quả |
|---|---|
| `true and false` | false |
| `true and null` | null |
| `false and null` | false |
| `true or null` | true |
| `false or null` | null |

Đây là logic ba giá trị của FEEL, không nên suy rằng mọi kết quả chưa biết tự là false. `instance of` hỗ trợ kiểm tra kiểu, còn kết quả logic cần được diễn giải theo ngữ cảnh. [Biểu thức Boolean FEEL](https://docs.camunda.io/docs/components/modeler/feel/language-guide/feel-boolean-expressions/).

Một phép kiểm `documentStatus = "COMPLETE"` trả false chưa đủ để kết luận trạng thái là `"MISSING"`. Nó còn có thể là `"UNVERIFIED"`, mã khác hoặc dữ liệu không phù hợp hợp đồng. Không dùng phủ định “không đủ” để tự tạo kết quả thiếu đã xác minh.

Cần giữ lý do và trạng thái rõ trong thiết kế. `null`, false, 0 và `""` có nghĩa khác nhau; không dùng chung một phép thay giá trị để làm mọi biểu thức có kết quả thuận tiện.

## 7. Kết hợp giá trị để chọn cấp trong miền đủ điều kiện

Chỉ sau khi tiền nguyên dương và chứng từ đã xác minh đủ, có thể dùng biểu thức:

```feel
if amountVnd < 20000000
then "HEAD"
else "DIRECTOR"
```

Trong miền đó:

| Tiền, đơn vị đồng | Kết quả |
|---:|---|
| 19999999 | `"HEAD"` |
| 20000000 | `"DIRECTOR"` |
| 20000001 | `"DIRECTOR"` |

Biểu thức này tự nó không kiểm tra tiền nguyên dương hoặc chứng từ. Nếu gọi sai miền với 0, nó có thể tạo nhãn HEAD; đó không phải kết quả được phép dùng trong quy trình bài. Cần bảo vệ điều kiện gọi và kiểm chứng mọi đường liên quan.

Với 25 triệu, chứng từ thiếu, phải trả bổ sung trước chọn cấp. Với chứng từ chưa xác minh, chưa đủ căn cứ chọn cấp; hành vi cụ thể cần xác nhận. Không dùng nhánh else của một kiểm tra trạng thái để đẩy tất cả sang giám đốc hoặc trưởng bộ phận.

Các mã HEAD/DIRECTOR là cấp yêu cầu, chưa phải người dùng cụ thể, quyền thao tác hoặc chấp thuận cuối cùng. Bài chưa có quyền duyệt thay, không tự cho cấp khác nhận khi người đúng cấp chưa sẵn có.

## 8. Ngày, giờ và ngày giờ trả lời những câu hỏi khác nhau

### Ngày: một ngày lịch

```feel
date("2026-12-15")
```

Giá trị này có năm, tháng, ngày nhưng không có mốc 09:00. Nó phù hợp câu hỏi về ngày lịch khi đủ nghĩa, không đủ để đo chờ theo phút trong cùng ngày.

### Giờ: giờ trong ngày

```feel
time("09:20:00")
```

Không tự biết đó là ngày nào. Nếu phân công 23:50 và bắt đầu 00:10 ngày sau, chỉ hai giờ không đủ thể hiện rõ hành trình. Không tự lấy trị tuyệt đối của hiệu để tạo kết quả có vẻ đúng.

### Ngày giờ: mốc trên hành trình

```feel
date and time("2026-12-15T09:20:00+07:00")
```

Trong ví dụ, `+07:00` ghi rõ độ lệch so với UTC. Một chuỗi `"2026-12-15T09:20:00+07:00"` vẫn là chuỗi trước khi được đưa qua hàm dựng/ánh xạ kiểu phù hợp. Hàm `date and time(...)` phân tích biểu diễn thời gian thành giá trị ngày giờ. [Hàm chuyển đổi FEEL](https://docs.camunda.io/docs/components/modeler/feel/builtin-functions/feel-built-in-functions-conversion/).

Các dữ liệu thực hành chọn cùng cơ sở thời gian. Ngoài bài, phải biết nguồn dùng giờ địa phương, offset hay quy ước nào; không trộn mốc có và không có thông tin múi giờ rồi giả định chúng chắc chắn so sánh được theo cùng nghĩa.

Ngày không tồn tại hoặc chuỗi sai định dạng cần được nhận diện theo hợp đồng và công cụ được dùng. Không thay bằng ngày hiện tại, đầu ngày hay một mốc cố định chỉ để phép tính chạy tiếp.

## 9. Khoảng thời gian: phút khác tháng

Hai nhóm cần phân biệt:

| Biểu thức | Kiểu ý nghĩa | Cách đọc |
|---|---|---|
| `duration("PT20M")` | Ngày/giờ/phút/giây | 20 phút |
| `duration("PT1H30M")` | Ngày/giờ/phút/giây | 1 giờ 30 phút |
| `duration("P1D")` | Ngày/giờ/phút/giây | Một khoảng ngày trong nhóm thời lượng này |
| `duration("P1M")` | Năm/tháng theo lịch | Một tháng |
| `duration("P1Y6M")` | Năm/tháng theo lịch | Một năm sáu tháng |

Chữ M sau T là phút; M ở phần năm/tháng là tháng. `P1M` và `PT1M` không cùng đơn vị. Không mặc định một tháng bằng 30 ngày khi yêu cầu chưa quy định cách tính theo lịch.

Ví dụ cộng khoảng thời gian:

```feel
date("2026-12-15") + duration("P1D")
```

Kết quả ngày 2026-12-16.

```feel
date and time("2026-12-15T09:00:00+07:00")
  + duration("PT20M")
```

Kết quả mốc 09:20 cùng ngày và offset trong ví dụ. Đây là phép tính minh họa, không tự tạo một hạn xử lý 20 phút hoặc timer nhắc việc.

Các phép toán thời gian cần đúng kiểu và cùng cơ sở. Một khoảng giờ liên tục không tự là thời gian làm việc theo lịch; cách trừ ngày nghỉ, giờ ngoài ca hoặc tính tháng theo quy định cần yêu cầu riêng.

## 10. Trừ hai mốc để đo chờ

Giả định:

- `assignedAt` là thời điểm phân công.
- `startedAt` là thời điểm người nhận của cùng lần đó bắt đầu.
- Hai giá trị đã là ngày giờ đúng nghĩa, liên kết đúng và có cơ sở thời gian nhất quán.

```feel
startedAt - assignedAt
```

Ví dụ đầy đủ:

```feel
date and time("2026-12-15T09:25:00+07:00")
  - date and time("2026-12-15T09:05:00+07:00")
```

Kết quả là khoảng 20 phút, có thể biểu diễn `duration("PT20M")`. Để biểu diễn số phút cho báo cáo, có thể chia khoảng đó cho một phút khi hai kiểu thời lượng phù hợp:

```feel
(startedAt - assignedAt) / duration("PT1M")
```

Không lấy thuộc tính thành phần `.minutes` làm tổng phút. Ví dụ `duration("PT1H30M").minutes` là thành phần 30 phút, trong khi toàn bộ khoảng là 90 phút. Phép chia cho một phút và thuộc tính thành phần trả lời hai câu hỏi khác nhau. [Biểu thức thời gian FEEL](https://docs.camunda.io/docs/components/modeler/feel/language-guide/feel-temporal-expressions/).

Một phép trừ âm là dấu hiệu cần xem thứ tự mốc, khóa liên kết và nguồn thời gian, không tự lấy trị tuyệt đối để che vấn đề. Nếu log được nhận muộn, thời điểm nhận không tự thay thế thời điểm nghiệp vụ xảy ra.

Không đo thời gian thao tác bằng khoảng nhận phiếu tới hoàn tất kiểm tra nếu chưa biết phần chờ bên trong. Tên biến phải phản ánh mốc thật, không chỉ mốc thuận tiện có sẵn.

## 11. Phân biệt chờ hoàn tất, tuổi chờ mở và dữ liệu chưa rõ

| Tình huống tại mốc chốt | Đại lượng có thể tính |
|---|---|
| Đã có mốc bắt đầu đúng cùng lần phân công | Chờ hoàn tất = bắt đầu − phân công |
| Được xác nhận còn chưa bắt đầu | Tuổi chờ mở = mốc chốt − phân công |
| Mốc bắt đầu vắng nhưng nguồn chưa xác minh | Chưa đủ dữ liệu để kết luận hai trạng thái trên |

Nếu `cutoffAt` là mốc chốt đã xác định, phép tính tuổi chờ trong trường hợp được xác nhận mở là:

```feel
(cutoffAt - assignedAt) / duration("PT1M")
```

Ví dụ phân công 09:20 và xác nhận chưa bắt đầu tại 10:00 cùng ngày/cơ sở thời gian: tuổi chờ mở 40 phút. Không ghi `startedAt = cutoffAt`; đó là hai trường có nghĩa khác nhau.

Mốc bắt đầu vắng không tự chứng minh còn mở nếu nguồn có thể mất event. Cần trạng thái hoặc đối soát phù hợp, không chỉ một biểu thức kiểm tra `null`. Một phản hồi/bản tin tới sai thứ tự cũng cần được đối soát trước khi suy ra thứ tự nghiệp vụ.

Báo trung bình chờ hoàn tất cùng số lượt đã bắt đầu; báo riêng số/tuổi chờ mở và phần chưa đủ dữ liệu. Không điền chờ bằng 0 cho lượt đang mở hoặc dùng tuổi chờ như thời gian đã hoàn tất.

## 12. Ví dụ độc lập: phép toán không tự bảo vệ định danh

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn riêng 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Giả định hai yêu cầu duy nhất đã thực hiện thành công và không có giao dịch khác.

Phép tính giá trị còn lại trên hai khoản duy nhất:

```feel
900000 - (300000 + 200000)
```

Kết quả 400000 đồng. Tổng hoàn là 500000 đồng. Nếu coi bản gửi lại như khoản thứ ba rồi trừ thêm 200000, biểu thức vẫn tính được nhưng sai đơn vị nghiệp vụ.

Không khử trùng theo số tiền hoặc mã đơn hàng đơn độc. Hai yêu cầu riêng cần được giữ, còn lần gửi lại cùng yêu cầu không tạo tác động lặp. Kiểu số đúng không thay thế việc chọn đúng tập dữ liệu hoặc kiểm soát lặp.

Với API giao hàng, sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn + mã sự kiện. Hai thành phần khóa là các mã cần giữ đúng nghĩa, không tự gộp khác vận đơn vì cùng mã event. Cùng cặp khóa khác nội dung cần đối soát; số trong mã không tự là thứ tự thời gian và thiếu event chưa chứng minh công việc không xảy ra.

Hai ví dụ độc lập với dữ liệu phiếu và mẫu số sai cấp bên dưới. Bài chưa cung cấp chính sách quyền duyệt hoàn hoặc chuyển trạng thái giao hàng đầy đủ, không suy ra chúng từ các phép tính/so sánh chuỗi.

## 13. Bài thực hành phần A: đọc biểu thức và kiểu

### Đề bài

Hãy ghi kiểu kết quả, ý nghĩa và điều kiện sử dụng cho các biểu thức:

1. `300000 + 200000`
2. `"300000"`
3. `true` và `"true"`
4. `amountVnd > 0 and floor(amountVnd) = amountVnd`, khi đầu vào đã là số.
5. `documentStatus = "COMPLETE"`
6. `date("2026-12-15")`
7. `time("09:20:00")`
8. `duration("P1M")` và `duration("PT1M")`
9. `(startedAt - assignedAt) / duration("PT1M")`
10. `duration("PT1H30M").minutes`

Sau đó:

- Cho ví dụ làm kiểm tra “chỉ cần dương” sai với căn cứ nguyên dương.
- Giải thích vì sao false từ phép so trạng thái COMPLETE không đủ để kết luận MISSING.
- Nêu khi nào biểu thức chọn HEAD/DIRECTOR được gọi và kết quả cho đúng 20 triệu.
- Phân biệt cộng 20 phút với tạo SLA/nhắc việc 20 phút.
- Nêu dữ liệu phải có trước khi dùng phép trừ thời gian.

### Gợi ý tự đối chiếu

1 cho số 500000, cần các số cùng đơn vị/phạm vi. 2 là chuỗi, chưa là số để tính. `true` là Boolean còn `"true"` là chuỗi. 4 cho Boolean kiểm điều kiện giá trị khi đã có số; 1.5 dương nhưng không nguyên, 20000000.0 vẫn nguyên. 5 kiểm mã đủ theo hợp đồng, không tự suy phủ định thành thiếu đã xác minh.

6 là ngày, 7 là giờ trong ngày, chưa đủ riêng lẻ cho hành trình qua ngày. `P1M` là một tháng theo lịch, `PT1M` là một phút. 9 cho số phút khi hai mốc đã đúng kiểu/cơ sở thời gian và cùng lần phân công. 10 là thành phần 30 phút, không phải tổng 90 phút.

Chỉ chọn cấp sau tiền nguyên dương và chứng từ đủ. Đúng 20 triệu phải DIRECTOR. Cộng thời lượng là phép tính; không tự tạo chính sách hạn, công việc nhắc hoặc quyền chuyển cấp. Cần các yêu cầu đó được xác nhận riêng.

## 14. Bài thực hành phần B: kiểu và chỉ số phiếu

### Đề bài

Có sáu lượt giả lập khác nhau. Số tiền là giá trị số, đơn vị đồng. Các mốc đều ngày 2026-12-15, offset +07:00; mốc chốt 10:00. Khi dùng FEEL, chuyển các giờ trong bảng thành giá trị ngày giờ đầy đủ như các ví dụ. Dữ liệu điều kiện/lần phân công đầu tiên và trạng thái mở được giả định đủ; dấu “—” không phải 0.

| Lượt | Tiền | Chứng từ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| F01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| F02 | 20.000.000 | Đủ; sau sai cấp có chuyển lại | Trưởng bộ phận | 09:05 | 09:25 |
| F03 | 0 | Dừng trước chứng từ/chọn cấp | Chưa chọn | — | — |
| F04 | 25.000.000 | Thiếu; trả trước chọn cấp | Chưa chọn | — | — |
| F05 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| F06 | 18.000.000 | Đủ; xác nhận chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:20 | — |

Không có thời điểm đúng cấp bắt đầu sau chuyển lại của F02. Bảng chưa cung cấp ai đã duyệt cuối cùng.

Thực hiện:

1. Nêu giá trị tiền nào đạt điều kiện và lượt nào được gọi biểu thức chọn cấp.
2. Viết đầu ra mã chuỗi mong đợi cho các lượt đủ điều kiện; so với cấp thực tế.
3. Dùng mẫu số lượt hợp lệ, đủ chứng từ có phân công đầu tiên để tính tỷ lệ sai cấp lần đầu.
4. Viết phép trừ FEEL đầy đủ cho F02, đổi sang phút và tính trung bình các lần đủ điều kiện đã bắt đầu.
5. Viết phép tính tuổi chờ mở F06, giải thích vì sao không điền mốc bắt đầu bằng 10:00.
6. Nêu phần chưa kết luận được về SLA, đúng cấp bắt đầu và phê duyệt cuối.
7. Nếu chỉ nhận chuỗi giờ hoặc bản tin đến muộn, cần làm rõ gì trước khi tính?

### Gợi ý tự đối chiếu

**Miền và cấp.** F01/F02/F04/F05/F06 có tiền nguyên dương nhưng F04 thiếu nên phải trả trước chọn cấp. Chỉ F01/F02/F05/F06 đủ điều kiện gọi biểu thức cấp, đầu ra lần lượt HEAD, DIRECTOR, DIRECTOR, HEAD. F03 tiền 0 không đi tiếp. F02 thực tế phân sai; đáp án mô hình không thay dữ liệu lịch sử.

**Sai cấp.** Một sai trên bốn lượt đủ điều kiện có phân công đầu tiên, tỷ lệ `1 / 4 * 100` = 25%. F03/F04 không thuộc mẫu số; sửa F02 sau đó không xóa sai lần đầu.

**Chờ.** Với F02, dùng phép trừ ngày giờ 09:25+07:00 và 09:05+07:00 trên cùng ngày như phần 10, được 20 phút. Chờ hoàn tất F01/F02/F05 lần lượt 10,20,30 phút; trung bình `(10 + 20 + 30) / 3` = 20 phút. Đây là chờ ở người nhận lần đầu, không tự là chờ tới đúng cấp.

F06 có tuổi chờ mở 40 phút từ 09:20 tới 10:00. Báo riêng, không điền 0 hoặc đưa 40 vào trung bình hoàn tất. Mốc chốt là mốc quan sát; đổi nó thành startedAt tạo sự kiện không có thật.

**Giới hạn.** Chưa có SLA để gọi 40 phút là vi phạm thời hạn. Thiếu mốc đúng cấp bắt đầu sau chuyển F02 nên chưa đo được chỉ số đó. Thiếu hành vi/danh tính/quyền lúc duyệt nên chưa biết ai đã chấp thuận cuối cùng. Nếu chỉ có chuỗi giờ, cần ngày, cơ sở múi giờ, cách chuyển đổi và ý nghĩa timestamp; nếu bản tin tới muộn, không dùng lúc nhận thay lúc hành vi mà chưa đối soát.

## 15. Chuẩn bị biểu thức để chuyển sang bảng quyết định

Trước khi sử dụng, BA nên ghi được:

- Tên biến, kiểu, đơn vị, nguồn và phiên bản đầu vào.
- Biểu thức là phép tính, so sánh hay tạo một giá trị đầu ra.
- Miền được gọi và điều kiện nào được bảo đảm ngoài biểu thức.
- Tập mã chuỗi và ý nghĩa Boolean, không đồng nhất false với chưa biết.
- Ngày/giờ/offset và nhóm thời lượng phù hợp.
- Cách phân biệt chờ hoàn tất, tuổi chờ mở và dữ liệu chưa xác minh.
- Ca số sai, phần lẻ, đúng mốc, chứng từ thiếu và thời gian qua ngày.
- Phần xử lý chưa có chính sách cần được xác nhận trước đặc tả đầy đủ.

Các biểu thức trong bài được dùng để giải thích logic; chưa có xác nhận chạy trên một engine cụ thể. Khi đưa vào công cụ, cần kiểm chứng kiểu, kết quả và cách hiển thị theo phiên bản được chọn, đồng thời giữ nguyên căn cứ nghiệp vụ và phạm vi.

Số, chuỗi, Boolean và thời gian đều có thể biểu diễn điều quen thuộc trong nghiệp vụ, nhưng mỗi kiểu bảo vệ một ý nghĩa khác nhau. Giữ rõ giá trị, đơn vị và điều kiện sử dụng giúp FEEL trả lời đúng câu hỏi thay vì chỉ tạo ra một kết quả có thể tính được.