# Phân rã quyết định phức tạp thành mạng quyết định có thể hiểu được

Một quyết định được viết thành một bảng rất lớn hoặc một đoạn điều kiện lồng nhau có thể khó đọc, khó xác nhận và khó tìm nguyên nhân khi sai. BA cần tách nó thành những câu hỏi nhỏ có ý nghĩa nghiệp vụ, nối bằng quan hệ phụ thuộc và giữ được cách giải thích kết quả cuối.

Phân rã không có nghĩa tạo một decision cho mỗi phép so sánh. Mục tiêu là làm rõ mỗi phần cần thông tin gì, trả lời điều gì và được dùng ra sao. Bài học sử dụng điều phối phiếu đề nghị chi để xây một mạng quyết định. Các trạng thái, tên trường và mã quyết định là quy ước thiết kế thực hành, không phải mô hình DMN đã được xuất để thực thi.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Chọn câu hỏi gốc và ranh giới của một quyết định.
- Tách các câu hỏi con có kết quả rõ.
- Nối phụ thuộc thông tin mà không nhầm với thứ tự task.
- Xác định hợp đồng dữ liệu và điều kiện được đánh giá.
- Tránh phân rã quá ít, quá nhiều hoặc tạo phụ thuộc vòng.
- Kiểm chứng từng quyết định và toàn mạng bằng ca biên.
- Giữ truy vết từ kết quả cuối về dữ liệu và quy tắc.

## 2. Bắt đầu từ câu hỏi gốc đúng phạm vi

Trong tình huống bài, câu hỏi phù hợp là:

> Phiếu đề nghị chi cần được điều phối theo hướng nào: sửa số tiền, bổ sung, làm rõ dữ liệu hay chuyển đến cấp xem xét?

Câu hỏi này có thể trả lời từ các điều kiện đã cho.

Câu “Khoản chi có được chấp thuận không?” rộng hơn. Bài chỉ cung cấp điều kiện đầu vào và ngưỡng cấp, chưa có toàn bộ tiêu chí xem xét nội dung. Không được phân rã rồi tự bổ sung tiêu chí để tạo một kết quả chấp thuận.

### 2.1. Mô tả quyết định gốc trước khi vẽ

| Nội dung | Cần xác định |
|---|---|
| Câu hỏi | Kết quả nghiệp vụ nào cần trả lời? |
| Đầu vào | Thông tin nào có hoặc cần được xác nhận? |
| Đầu ra | Các kết quả có nghĩa rõ là gì? |
| Phạm vi | Đối tượng và phiên bản dữ liệu nào? |
| Căn cứ | Quy tắc nào được dùng? |
| Ngoài phạm vi | Điều gì chưa được phép suy ra? |

Định nghĩa câu hỏi gốc giúp tránh đưa cả một quy trình, hàng đợi hoặc mọi công việc vận hành vào một decision.

## 3. Căn cứ nghiệp vụ và giả định của bài

### 3.1. Quy tắc bắt buộc

1. Kiểm tra số tiền trước: phải là số nguyên dương. Số 0, âm và có phần thập phân không hợp lệ; không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp không đồng nghĩa khoản chi đã được đồng ý. Không có dữ kiện về SLA, ủy quyền, tự duyệt hoặc danh mục chứng từ cụ thể.

### 3.2. Giả định để làm mô hình đủ cụ thể

- Phiếu có mã và lần gửi/phiên bản.
- Người đề nghị sửa và bổ sung.
- Số tiền không hợp lệ được trả sửa; đây là cách xử lý giả định cho bài.
- Kế toán hoặc vai trò chuyên môn xác nhận chứng từ theo tiêu chí được nghiệp vụ chốt.
- Mạng quyết định sử dụng kết quả xác nhận chứng từ, không tự xác minh mọi nội dung tài liệu.
- Sau gửi lại, kiểm tra dữ liệu hiện tại từ số tiền trước.
- Đầu ra của mạng là hướng điều phối, chưa trực tiếp tạo phân công hoặc quyết định chấp thuận.

Trạng thái “cần làm rõ” được dùng để không coi thông tin chưa xác nhận là đủ. Ai xử lý và cách làm cụ thể cần được tổ chức xác nhận.

## 4. Từ một đoạn lồng nhau đến các câu hỏi con

Một mô tả chưa phân rã thường giống:

> Nếu tiền hợp lệ thì xem hồ sơ, nếu đủ thì xem ngưỡng, nếu dưới ngưỡng chuyển trưởng bộ phận, còn từ ngưỡng chuyển giám đốc; nếu thiếu thì bổ sung, nếu chưa biết thì làm rõ; dữ liệu sai thì sửa.

Có ít nhất bốn câu hỏi có ý nghĩa:

| Mã | Câu hỏi | Kết quả chính |
|---|---|---|
| D1 | Số tiền của lần gửi hợp lệ không? | Hợp lệ/không hợp lệ/chưa xác nhận, kèm giá trị đã xác thực nếu có |
| D2 | Đầu vào đã sẵn sàng chọn cấp chưa? | Sai số tiền/cần bổ sung/cần làm rõ/sẵn sàng |
| D3 | Cấp nào phải xem xét khi sẵn sàng? | Trưởng bộ phận hoặc giám đốc; chưa có cấp nếu chưa sẵn sàng |
| D4 | Hướng điều phối của phiếu là gì? | Sửa số tiền/bổ sung/làm rõ/chuyển xem xét, kèm cấp khi có |

D2 tập hợp kết quả điều kiện. D3 chỉ làm phần phân cấp. D4 diễn đạt kết quả cuối cho nơi sử dụng.

Cách tách này là một lựa chọn thiết kế. Nếu phạm vi nhỏ, D1 và D2 có thể được quản lý cùng một phần logic. Nếu cần dùng lại hoặc kiểm chứng riêng, tách có thể hữu ích. Không có mục tiêu phải đạt một số decision cố định.

## 5. Tiêu chí chọn ranh giới quyết định

Một quyết định con thường đáng giữ riêng khi:

- Nó trả lời một câu hỏi nghiệp vụ rõ.
- Có đầu vào và đầu ra ổn định về ý nghĩa.
- Có thể kiểm chứng độc lập.
- Được dùng ở nhiều nơi hoặc có nguồn quy tắc riêng.
- Khi sai, người phân tích có thể xác định trách nhiệm và nguyên nhân của phần đó.

Không nên tạo decision riêng chỉ vì trong biểu thức có thêm một phép “và” hoặc một dấu so sánh.

### 5.1. Đừng dùng task làm tên quyết định

| Tên task | Câu hỏi quyết định liên quan |
|---|---|
| Kiểm tra số tiền | Số tiền hợp lệ không? |
| Gửi yêu cầu bổ sung | Phiếu cần bổ sung không, vì điều kiện nào? |
| Phân công phiếu | Cấp nào phải nhận để xem xét? |
| Ghi kết quả | Hướng điều phối hoặc quyết định đã được xác định là gì? |

Task thực hiện công việc hoặc tạo tác động. Decision xác định câu trả lời. Một task có thể sử dụng kết quả của nhiều decision.

### 5.2. Đừng phân rã thành toàn bộ sơ đồ tổ chức

Các decision không cần được chia chỉ vì phòng ban khác nhau. Cùng một câu hỏi có thể được hệ thống hỗ trợ hoặc con người đánh giá theo thiết kế. Trách nhiệm thực hiện vẫn cần mô tả, nhưng không thay thế ranh giới logic.

## 6. Hợp đồng dữ liệu của từng quyết định

### 6.1. D1 — Kiểm tra số tiền

| Thành phần | Nội dung |
|---|---|
| Đầu vào | Giá trị số tiền gốc của lần gửi, đơn vị và hợp đồng nhận dữ liệu |
| Đầu ra | Trạng thái kiểm tra; số tiền đã xác thực nếu hợp lệ |
| Điều kiện hợp lệ | Là số nguyên lớn hơn 0 |
| Không được làm | Làm tròn hoặc thay giá trị để đánh dấu hợp lệ |
| Bằng chứng | Giá trị gốc, kết quả, mã phiếu và phiên bản |

Một kết quả minh họa:

```json
{
  "trang_thai": "HOP_LE",
  "so_tien_da_xac_thuc_vnd": 20000000
}
```

Nếu không hợp lệ, không tạo số tiền đã xác thực bằng cách sửa ngầm. Nếu giá trị chưa đủ để giải nghĩa theo hợp đồng, dùng trạng thái cần xác nhận dữ liệu, chưa được chọn cấp.

### 6.2. D2 — Xác định trạng thái đầu vào

D2 nhận:

- Kết quả D1.
- Kết quả chứng từ thuộc cùng phiếu và lần gửi.

Đầu ra đề xuất:

| Giá trị | Ý nghĩa |
|---|---|
| SAI_SO_TIEN | Đã có kết quả số tiền không hợp lệ |
| CAN_BO_SUNG | Số tiền hợp lệ, chứng từ được xác nhận thiếu |
| CAN_LAM_RO | Chưa đủ kết quả đáng tin để xác nhận sẵn sàng |
| SAN_SANG | Số tiền hợp lệ và chứng từ đủ |

Kết quả chứng từ là dữ liệu từ hoạt động xác nhận theo quy trình. Việc D2 sử dụng nó không có nghĩa mọi chứng từ được kiểm tra tự động trong DMN.

### 6.3. D3 — Xác định cấp

D3 cần:

- D2 xác nhận SAN_SANG.
- Giá trị đã xác thực từ D1 của đúng lần gửi.

Đầu ra là vai trò:

- TRUONG_BO_PHAN.
- GIAM_DOC.

Khi chưa sẵn sàng, chưa có vai trò được chọn. Có thể dùng trạng thái kết quả “chưa đánh giá cấp” và trường cấp chưa có theo hợp đồng; đó không phải một cấp duyệt mặc định.

### 6.4. D4 — Xác định hướng điều phối

| Trạng thái D2 | D3 | Hướng D4 |
|---|---|---|
| SAI_SO_TIEN | Chưa chọn | Sửa số tiền theo giả định bài |
| CAN_BO_SUNG | Chưa chọn | Bổ sung chứng từ |
| CAN_LAM_RO | Chưa chọn | Làm rõ dữ liệu |
| SAN_SANG | Trưởng bộ phận | Chuyển xem xét tại trưởng bộ phận |
| SAN_SANG | Giám đốc | Chuyển xem xét tại giám đốc |

Nếu D2 sẵn sàng nhưng D3 không có kết quả hợp lệ, đây là tình huống cần xử lý hợp đồng/logic. Không tự chọn một vai trò để lấp chỗ trống.

D4 trả hướng đi cho quy trình. Nó chưa gửi thông báo, tạo công việc hoặc thay người duyệt ra quyết định.

## 7. Dựng mạng phụ thuộc

### 7.1. Các quan hệ thông tin

- Số tiền đầu vào cung cấp cho D1.
- D1 cung cấp trạng thái cho D2.
- Kết quả chứng từ cung cấp cho D2.
- D1 cung cấp giá trị đã xác thực cho D3.
- D2 cung cấp điều kiện sẵn sàng cho D3.
- D2 và kết quả D3 cung cấp cho D4.

Phác thảo sau là **sơ đồ khái niệm, không phải bản vẽ đầy đủ ký pháp DRD**:

```text
Số tiền đầu vào ---> D1: Số tiền hợp lệ?
                         |              |
                         v              v
Kết quả chứng từ ---> D2: Sẵn sàng? --> D3: Cấp nào?
                         |              |
                         +------> D4: Hướng điều phối?
```

Trong DRD, các quan hệ này là yêu cầu thông tin, không phải sequence flow. Một knowledge source có thể thể hiện căn cứ quy tắc. Nếu tách logic dùng lại thành BKM, quan hệ sử dụng tri thức cần được mô tả phù hợp; không bắt buộc thêm BKM cho từng decision.

### 7.2. Dùng chung dữ liệu thay vì diễn giải lại

D3 nên dùng số tiền đã xác thực từ D1, không tự đọc một trường khác có thể thuộc phiên bản mới hoặc đơn vị khác.

D2 và D3 phải gắn với cùng lần gửi. Không ghép chứng từ “đủ” của bản trước với số tiền của bản sau rồi coi toàn bộ đã được xác nhận.

Việc dùng chung kết quả giúp giảm diễn giải khác nhau, nhưng không tự chứng minh dữ liệu nguồn đúng. Hợp đồng và bằng chứng vẫn cần thiết.

## 8. Viết logic từng phần

### 8.1. Logic D1

Mã giả giải thích:

```text
Nếu giá trị chưa xác định được theo hợp đồng:
    Trả "CHUA_XAC_NHAN", chưa có số tiền đã xác thực.
Nếu giá trị là số nguyên dương:
    Trả "HOP_LE" và giá trị đó.
Các giá trị số không đáp ứng:
    Trả "KHONG_HOP_LE", không sửa hoặc làm tròn.
```

Đây là mã giả, không phải biểu thức FEEL hoặc mã DMN thực thi.

Các ca 0, âm và có phần thập phân phải không hợp lệ. Không tự bổ sung mức tiền tối thiểu khác ngoài lớn hơn 0.

### 8.2. Logic D2

| Kết quả D1 | Kết quả chứng từ | D2 |
|---|---|---|
| Không hợp lệ | Không cần dùng để kết luận | SAI_SO_TIEN |
| Chưa xác nhận | Bất kỳ thông tin hiện có | CAN_LAM_RO |
| Hợp lệ | Thiếu | CAN_BO_SUNG |
| Hợp lệ | Chưa xác nhận/chưa có căn cứ phù hợp | CAN_LAM_RO |
| Hợp lệ | Đủ | SAN_SANG |

“Không cần dùng” ở hàng đầu không cho phép làm bước kiểm tra chứng từ trước. Nó nói rằng logic đã xác định không sẵn sàng do số tiền. Quy trình thực tế vẫn kiểm tra số tiền trước, chỉ khi hợp lệ mới kiểm tra chứng từ.

Nếu đầu vào cho thấy những kết quả mâu thuẫn về phiên bản, cần xử lý tính nhất quán, không chọn hàng thuận lợi để cho sẵn sàng.

### 8.3. Logic D3

Chỉ khi D2 là SAN_SANG:

| Số tiền đã xác thực | Cấp |
|---:|---|
| < 20.000.000 đồng | Trưởng bộ phận |
| >= 20.000.000 đồng | Giám đốc |

Nếu D2 chưa sẵn sàng, phần phân cấp không được tạo vai trò. Không tính sẵn giám đốc cho phiếu thiếu chứng từ rồi chờ bổ sung.

Các bảng trên minh họa logic nghiệp vụ. Mô hình thực thi còn cần khai báo kiểu, cấu trúc biểu thức và các thiết lập phù hợp của công cụ.

### 8.4. Logic D4

D4 ánh xạ trạng thái đầu vào và cấp đã được xác định sang một hướng điều phối. Nó không được biến “chuyển xem xét” thành “chấp thuận”.

Khi dữ liệu hoặc đầu ra không khớp hợp đồng, giữ tình huống cần làm rõ. Không dùng một nhánh mặc định cho giám đốc hoặc tự phê duyệt.

## 9. Phụ thuộc không thay thế thứ tự nghiệp vụ

Một trình thực thi có thể xem xét các decision theo nhu cầu kết quả. DRD mô tả quan hệ cần thông tin; bản thân nó không mô tả việc người kiểm tra phải làm gì trước.

Trong bài phải giữ:

```text
Kiểm tra số tiền thực tế
  -> Chỉ khi hợp lệ mới xác nhận chứng từ
  -> Chỉ khi đủ mới chọn cấp
  -> Phân công
  -> Người đúng cấp xem xét
```

Nếu yêu cầu đánh giá D4 kéo theo việc xem xét D3 như một phụ thuộc, logic D3 vẫn phải không tạo cấp khi D2 chưa sẵn sàng. Đồng thời, quy trình không được dùng mạng để hợp thức hóa việc kiểm tra chứng từ trước hoặc tạo cấp sớm.

Vẽ D1 → D2 không tự là bằng chứng thứ tự đã diễn ra. Cần dữ liệu sự kiện và điều kiện trong phần thực hiện.

### 9.1. Vòng gửi lại thuộc quy trình và lần đánh giá mới

Khi phiếu thiếu chứng từ được bổ sung, dùng một lần đánh giá trên dữ liệu hiện tại. Không nối D4 quay về D1 trong mạng chỉ để diễn đạt người dùng gửi lại.

Phụ thuộc vòng như D1 cần kết quả D4 và D4 lại cần D1 không cung cấp một căn cứ tính toán rõ. Cần xem lại ranh giới hoặc dữ liệu đầu vào. Vòng đời công việc được mô tả trong quy trình, không thay bằng vòng phụ thuộc quyết định.

### 9.2. Kết quả cần giữ theo phiên bản

Mỗi lần đánh giá nên nối được:

- Phiếu và lần gửi.
- Đầu vào và các kết quả con.
- Quy tắc/phiên bản liên quan.
- Kết quả D4.
- Sự kiện phân công thực tế nếu có.

Sửa hoặc gửi lại không xóa các sự kiện ban đầu cần để đối chiếu. Một lần chạy kiểm tra lại dữ liệu cũ cũng phải tách khỏi việc tạo phân công mới.

## 10. Dấu hiệu phân rã chưa tốt

| Dấu hiệu | Vấn đề | Hướng xem lại |
|---|---|---|
| Một decision chứa mọi kiểm tra, gửi thông báo và phê duyệt | Trộn logic với tác động/quy trình | Tách câu hỏi và công việc |
| Mỗi phép so sánh là một decision riêng | Mạng nhiều nút nhưng ít ý nghĩa nghiệp vụ | Gom theo một câu hỏi và kết quả |
| Nhiều decision tự hiểu “đủ điều kiện” khác nhau | Không nhất quán | Định nghĩa và dùng cùng kết quả |
| Dữ liệu được đọc lại từ nhiều bản | Có thể trộn phiên bản | Hợp đồng và nguồn dữ liệu chung |
| D3 luôn trả vai trò dù D2 chưa sẵn sàng | Bỏ điều kiện tiên quyết | Bảo vệ phần chọn cấp |
| D4 tự tạo quyết định chấp thuận | Vượt dữ kiện | Giữ đầu ra hướng điều phối |
| Mạng có vòng để mô tả gửi lại | Nhầm phụ thuộc với luồng | Vòng ở quy trình, lần đánh giá mới |
| Không giải thích được kết quả gốc qua kết quả con | Phân rã chưa tạo khả năng hiểu | Xem lại ý nghĩa và truy vết |

Số lượng nút ít hơn hoặc nhiều hơn chưa tự chứng minh chất lượng. Cần xem người nghiệp vụ có hiểu được và các phần có thể kiểm chứng đúng phạm vi không.

## 11. Kiểm chứng từng decision và toàn mạng

### 11.1. Từ phần nhỏ đến kết quả gốc

| Phần | Cần kiểm tra |
|---|---|
| D1 | 0, âm, thập phân, số nguyên dương và đầu vào chưa rõ |
| D2 | Hợp lệ/không hợp lệ cùng trạng thái chứng từ; không coi chưa biết là đủ |
| D3 | Điều kiện được chọn và các giá trị ngay dưới/đúng/trên ngưỡng |
| D4 | Hướng xử lý khớp trạng thái, không tự phê duyệt |
| Liên kết | Cùng phiếu/phiên bản, dữ liệu không bị đổi nghĩa |
| Nơi sử dụng | Hướng điều phối được quy trình thực hiện đúng |

### 11.2. Ca đi xuyên toàn mạng

| Ca | Số tiền | Chứng từ | Kết quả gốc mong đợi |
|---|---:|---|---|
| T01 | 0 | Chưa kiểm tra | Sửa số tiền theo giả định; chưa có cấp |
| T02 | -1.000 | Chưa kiểm tra | Sửa số tiền; chưa có cấp |
| T03 | 19.500.000,5 | Chưa kiểm tra | Không hợp lệ, không làm tròn |
| T04 | 19.999.999 | Đủ | Chuyển xem xét tại trưởng bộ phận |
| T05 | 20.000.000 | Đủ | Chuyển xem xét tại giám đốc |
| T06 | 20.000.000 | Thiếu | Bổ sung trước, chưa có cấp |
| T07 | 20.000.000 | Chưa xác nhận | Làm rõ, chưa có cấp |

T01–T03 không đi trước sang đánh giá chứng từ. T06 không trả cấp giám đốc như một kết quả dự kiến. T05 chỉ chuyển xem xét, chưa kết luận đồng ý khoản chi.

Cũng cần thử kết quả con không khớp: D2 sẵn sàng nhưng thiếu số tiền đã xác thực, hoặc D3 không có vai trò hợp lệ. Đây là lỗi hợp đồng cần làm rõ, không là lý do tự chọn một nhánh.

### 11.3. Phân biệt lỗi logic và lỗi sử dụng

Nếu D3 trả giám đốc nhưng công việc đến trưởng bộ phận, cần kiểm tra phân công và ánh xạ, không chỉ sửa bảng ngưỡng.

Nếu D1 đúng nhưng D2 dùng chứng từ của bản cũ, cần kiểm tra dữ liệu và liên kết.

Nếu mọi kết quả con đúng nhưng D4 ghi “đã chấp thuận”, cần sửa ý nghĩa đầu ra. Kiểm chứng mạng giúp xác định sai lệch nằm ở đâu.

## 12. Liên hệ với chỉ số vận hành

Mạng quyết định hỗ trợ xác định cấp theo quy tắc. Để đo thực tế, cần thêm sự kiện phân công và xem xét.

Bài dùng:

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ tại lúc liên quan. Sửa cấp không xóa lỗi đầu. Phiếu chưa đủ điều kiện bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp. Mẫu số bằng 0 thì chưa xác định.

Phiếu chưa bắt đầu tại chốt báo tuổi hàng đợi, không gán chờ bằng 0. Đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu. Mốc hoàn tất quyết định không thay bắt đầu. Thời gian chuẩn bị/bổ sung ngoài hàng đợi cần đo riêng.

Ví dụ dữ liệu đo độc lập với các ca thử T01–T07:

- 5 phiếu đủ điều kiện đã phân công, 1 sai lần đầu rồi sửa: tỷ lệ sai cấp 20%.
- 3 phiếu có chờ 10, 20, 30 phút: trung bình 20 phút trên đúng 3.
- 1 phiếu chưa bắt đầu, tuổi hàng đợi 40 phút: báo riêng.
- 1 phiếu đã bắt đầu nhưng thiếu mốc: báo thiếu dữ liệu.

Không dùng số ca thử logic làm mẫu số tỷ lệ vận hành. Không coi mạng đúng trên ví dụ là bằng chứng thực tế không sai cấp.

Để điều tra, nối được D1–D4, phiên bản và cấp theo quy tắc với cấp đầu thực tế. Khi chờ tăng, cần khảo sát thêm nguồn lực và cách nhận việc; DRD không tự chỉ ra năng lực hàng đợi.

## 13. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Chọn câu hỏi và ranh giới

Yêu cầu:

1. Viết câu hỏi gốc trong phạm vi dữ kiện.
2. Giải thích vì sao không dùng câu “khoản chi được chấp thuận không?”.
3. Chọn ba hoặc bốn câu hỏi con có ý nghĩa.
4. Với mỗi câu, ghi đầu vào, đầu ra và căn cứ.
5. Chỉ ra task nào thuộc quy trình, không phải decision.

### Bài 2. Lập mạng phụ thuộc

Dùng D1–D4:

1. Vẽ quan hệ thông tin giữa các decision và input data.
2. Nêu dữ liệu nào được dùng chung.
3. Ghi điều kiện để D3 tạo cấp.
4. Giải thích vì sao không dùng vòng D4 → D1 để thể hiện gửi lại.
5. Nêu cách giữ kết quả lần trước khi phiếu được bổ sung.

### Bài 3. Kiểm chứng các ca

Với mỗi ca, xác định D1, D2, D3 và D4:

| Ca | Số tiền, đồng | Chứng từ |
|---|---:|---|
| C01 | 0 | Chưa kiểm tra |
| C02 | 19.500.000,5 | Chưa kiểm tra |
| C03 | 19.999.999 | Đủ |
| C04 | 20.000.000 | Đủ |
| C05 | 20.000.000 | Thiếu |
| C06 | 20.000.000 | Chưa xác nhận |

Giải thích riêng sự khác nhau giữa C04 và C05. Không làm tròn C02.

### Bài 4. Đánh giá thiết kế

Đánh giá:

- A: Tạo một decision cho từng toán tử để mạng thật chi tiết.
- B: D2 và D3 tự đọc dữ liệu mới nhất từ hai nơi, không giữ phiên bản.
- C: Chỉ tạo vai trò khi D2 sẵn sàng, đầu vào đã xác thực cùng lần gửi.
- D: D4 trả “đã chấp thuận” khi D3 là giám đốc.
- E: Mũi tên D1 → D2 tự chứng minh kiểm tra số tiền đã xảy ra trước.
- F: Mỗi lần gửi lại tạo một lần đánh giá liên kết cùng phiếu và phiên bản tương ứng.
- G: D3 trả đúng nên không cần kiểm tra nơi phân công.

## 14. Tự đối chiếu

### Đối chiếu Bài 1

Câu hỏi gốc có thể là hướng điều phối phiếu. Chọn ba hoặc bốn decision tùy mức cần hiểu, miễn mỗi phần có nghĩa và các điều kiện được giữ.

Chưa có đủ tiêu chí để kết luận đồng ý khoản chi. Ngưỡng chỉ xác định cấp. Không tự thêm tiêu chí nội dung.

Các câu hỏi con phù hợp là tính hợp lệ số tiền, trạng thái sẵn sàng, cấp theo quy tắc và hướng điều phối. Gửi thông báo, nhận bản bổ sung, tạo công việc và thực hiện xem xét là task thuộc quy trình.

### Đối chiếu Bài 2

D1 nhận số tiền gốc. D2 cần D1 và kết quả chứng từ. D3 cần trạng thái D2 và giá trị đã xác thực D1. D4 cần D2 và kết quả D3 phù hợp điều kiện.

Dữ liệu số tiền đã xác thực và trạng thái đủ điều kiện cần dùng nhất quán. D3 chỉ tạo vai trò khi D2 sẵn sàng và dữ liệu cùng lần gửi.

Gửi lại là sự kiện/vòng của quy trình, dẫn đến một lần đánh giá mới. Vòng phụ thuộc không mô tả đúng cách công việc quay lại. Giữ kết quả và dữ liệu trước để truy vết, không ghi đè các sự kiện cần dùng đối chiếu.

### Đối chiếu Bài 3

| Ca | D1 | D2 | D3 | D4 |
|---|---|---|---|---|
| C01 | Không hợp lệ | SAI_SO_TIEN | Chưa chọn | Sửa số tiền |
| C02 | Không hợp lệ | SAI_SO_TIEN | Chưa chọn | Sửa số tiền, không làm tròn |
| C03 | Hợp lệ | SAN_SANG | Trưởng bộ phận | Chuyển xem xét tương ứng |
| C04 | Hợp lệ | SAN_SANG | Giám đốc | Chuyển xem xét tương ứng |
| C05 | Hợp lệ | CAN_BO_SUNG | Chưa chọn | Bổ sung chứng từ |
| C06 | Hợp lệ | CAN_LAM_RO | Chưa chọn | Làm rõ dữ liệu |

C04 đủ điều kiện nên đúng 20 triệu thuộc giám đốc. C05 chưa đủ chứng từ nên chưa được chọn cấp, dù số tiền bằng cùng ngưỡng.

Kết quả sửa tiền và làm rõ là cách tổ chức hướng điều phối của mô hình thực hành. Quy tắc bắt buộc vẫn là không đi tới chọn cấp trên đầu vào chưa đủ.

### Đối chiếu Bài 4

A có nguy cơ phân rã quá mức. Ranh giới nên theo câu hỏi có ý nghĩa, không theo số toán tử.

B có nguy cơ trộn dữ liệu và tạo kết quả khó giải thích. Cần cùng phiếu, lần gửi và nguồn phù hợp.

C phù hợp với điều kiện chọn cấp.

D vượt dữ kiện. Vai trò được chọn không đồng nghĩa chấp thuận.

E nhầm phụ thuộc với bằng chứng thứ tự. Cần quy trình và dấu vết thực hiện.

F phù hợp với vòng đời hồ sơ và truy vết nếu giữ đúng dữ liệu.

G bỏ qua nơi sử dụng. Đầu ra đúng có thể bị ánh xạ hoặc phân công sai.

## 15. Hoàn thiện mạng có thể hiểu và giải thích

Một mạng quyết định hữu ích cho phép người đọc đi từ kết quả gốc về từng câu hỏi con, dữ liệu và căn cứ. Nó cũng cho biết phần chưa xác nhận và điều kiện nào ngăn tạo kết quả quá sớm.

Khi thay đổi, xem decision nào bị ảnh hưởng, hợp đồng nào đổi và nơi sử dụng nào cần kiểm chứng. Không phải thêm một quy tắc là phải thêm một node; cũng không phải giữ nguyên sơ đồ là logic không đổi.

Hồ sơ BA nên có câu hỏi gốc, hợp đồng từng decision, mạng phụ thuộc, logic minh họa, quy tắc nguồn, ca kiểm chứng và liên kết với quy trình. Cách tổ chức này giúp mô hình đủ nhỏ để hiểu nhưng vẫn đủ rõ để áp dụng và tìm nguyên nhân khi kết quả không đúng.
