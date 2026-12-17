# Mô tả luồng chính, luồng thay thế và luồng ngoại lệ

Một mô tả chỉ có “người dùng gửi phiếu, hệ thống chọn người duyệt” chưa cho biết chuyện gì xảy ra khi số tiền có phần lẻ, chứng từ thiếu hoặc phản hồi bị mất. Nếu bổ sung các tình huống này bằng một câu “xử lý lỗi phù hợp”, người thực hiện vẫn phải tự quyết những điều ảnh hưởng đến tiền, thẩm quyền và trạng thái giao dịch.

Luồng chính, luồng thay thế và luồng ngoại lệ giúp tổ chức các đường đi của cùng một mục tiêu sử dụng. Mỗi nhánh cần gắn với một điểm rẽ, một điều kiện, các bước xử lý và nơi kết thúc hoặc quay lại. Viết rõ những phần này giúp các bên theo được một tình huống mà không phải đoán ý nghĩa của từ “tiếp tục”.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn luồng chính gắn với mục tiêu của tác nhân và ranh giới đang đặc tả.
- Phân biệt đường đi thành công khác với nhánh không hoàn thành mục tiêu hoặc kết quả chưa rõ.
- Viết nhánh có điểm rẽ, điều kiện, hành vi, kết quả và điểm quay lại/kết thúc cụ thể.
- Giữ thứ tự kiểm tra, quy tắc và điều kiện biên khi mô tả nhiều đường đi.
- Chuyển các đường đi thành tình huống kiểm tra và câu hỏi cần xác nhận thêm.

## 1. Ba loại luồng theo một quy ước rõ

| Loại | Ý nghĩa dùng trong bài | Ví dụ |
|---|---|---|
| Luồng chính | Một đường đi thành công tiêu biểu, thể hiện mục tiêu sử dụng trong điều kiện đã nêu. | Gửi phiếu đủ điều kiện dưới 20 triệu đồng và nhận kết quả phân trưởng bộ phận. |
| Luồng thay thế | Đường đi khác luồng chính, vẫn đạt mục tiêu trong phạm vi. | Phiếu đủ điều kiện từ 20 triệu đồng được phân giám đốc. |
| Luồng ngoại lệ | Nhánh khiến luồng chính không thể tiếp tục như dự kiến, cần trả lại, dừng hoặc xử lý riêng. | Tiền không hợp lệ, thiếu chứng từ hoặc chưa biết kết quả tạo phân công do mất phản hồi. |

Đây là quy ước để đọc thống nhất. Có tổ chức gọi nhánh thiếu chứng từ là luồng thay thế nghiệp vụ, có nơi gọi là ngoại lệ dự kiến. Nhãn không quan trọng bằng nội dung: điều kiện nào kích hoạt, có phân công hay không và mục tiêu đã hoàn thành đến đâu.

Một ngoại lệ có thể được dự kiến từ đầu, không nhất thiết là sự cố bất ngờ. Một lỗi kỹ thuật cũng không tự cho phép thay đổi chính sách. Nếu công cụ bị gián đoạn, quy tắc số tiền, chứng từ và thẩm quyền vẫn là căn cứ cần giữ.

### Luồng chính không nhất thiết là đường có tần suất cao nhất

Chọn một đường thành công rõ, đủ giúp người đọc hiểu tương tác cơ bản. Nếu gọi nó là trường hợp phổ biến nhất, cần dữ liệu tần suất. Không tự cho rằng phiếu dưới 20 triệu xuất hiện nhiều hơn chỉ vì dùng nó làm luồng chính.

Luồng chính cũng không phải danh sách mọi khả năng. Nếu mỗi bước chứa nhiều “nếu”, nên tách nhánh hoặc liên kết bảng quyết định để người đọc theo được một đường rõ ràng.

## 2. Đặt mục tiêu và ranh giới trước khi chia nhánh

Cùng câu “duyệt phiếu” có thể được hiểu là gửi, phân công, xem xét hoặc chấp thuận khoản chi. Trước khi viết luồng, cần xác định mục tiêu cùng điểm kết thúc.

Mẫu thông tin đầu use case:

```text
Mã và tên:
Mục tiêu của tác nhân:
Đối tượng/ranh giới giải pháp:
Tác nhân chính, tác nhân hoặc hệ thống hỗ trợ:
Sự kiện kích hoạt:
Tiền điều kiện thực sự có trước:
Kết quả thành công trong phạm vi:
Những điều phải giữ khi không hoàn thành:
Quy tắc, dữ liệu và nguồn liên quan:
Câu hỏi chưa có căn cứ:
```

Trong bài, mục tiêu là **gửi phiếu để được kiểm tra đầu vào và phân công đến cấp có thẩm quyền khi đủ điều kiện**. Điểm kết thúc thành công là có kết quả phân công đúng, chưa phải khoản chi đã được chấp thuận hoặc thanh toán.

Nếu muốn mô tả toàn bộ đến quyết định chi, cần thêm hành vi xem xét, quyền, kết quả và ngoại lệ tương ứng. Không kéo dài luồng chỉ bằng một bước “người duyệt xử lý” rồi xem mọi chính sách còn thiếu là đã được giải quyết.

### Tiền điều kiện không được che mất nhánh cần kiểm tra

“Phiếu luôn có số tiền hợp lệ và đủ chứng từ” không phù hợp làm tiền điều kiện cho toàn bộ chức năng tiếp nhận của tình huống này, vì chức năng phải xử lý đầu vào không đạt. Cần cho phép dữ liệu sai xuất hiện để mô tả hành vi chặn hoặc trả lại.

Một thành phần bên trong có thể chỉ nhận phiếu đã kiểm tra nếu phần bảo đảm điều kiện đó được giao rõ ở bước trước. Khi đó phải liên kết trách nhiệm, kênh và bằng chứng, không để mọi bên đều nghĩ người khác đã kiểm tra.

Các điều kiện về tài khoản, quyền truy cập, kênh hoặc môi trường phải dựa trên bối cảnh được xác nhận. Chưa có dữ kiện thì ghi câu hỏi, không tự thêm cơ chế xác thực như chính sách đã có.

## 3. Viết luồng chính theo các bước có ý nghĩa

Một bước cần nói rõ ai làm, hành động gì và kết quả nào chuyển sang bước tiếp. Có thể xen kẽ tác nhân và giải pháp, giữ mức nghiệp vụ thay vì mô tả mọi cú nhấp.

| Cách viết yếu | Điều cần làm rõ |
|---|---|
| Hệ thống xử lý phiếu. | Kiểm tra, chọn cấp, tạo phân công hay thông báo? |
| Người dùng nhập đúng. | Dữ liệu nào, kiểm tra gì, sai thì đi nhánh nào? |
| Duyệt thành công. | Thành công là phân công, xem xét hay chấp thuận? |
| Nếu lỗi thì xử lý như bình thường. | Lỗi tại bước nào, dữ liệu/trạng thái nào còn đúng, ai tiếp tục? |
| Sau bổ sung, quay lại luồng. | Quay lại bước nào, có kiểm tra lại tiền không, cùng phiếu/phiên bản nào? |

Đánh số bước ổn định trong phiên bản để tham chiếu nhánh. Khi thêm/xóa bước, kiểm tra các điểm rẽ và điểm quay lại liên quan. Một nhánh ghi “quay lại bước 4” có thể trở nên sai nếu bước 4 đã đổi từ kiểm tra tiền thành tạo phân công.

Không cần một bước cho mỗi trường nhập hoặc điều khiển giao diện nếu điều đó không làm rõ hành vi. Chi tiết thao tác có thể nằm ở đặc tả giao diện hoặc ca kiểm thử, liên kết cùng luồng.

## 4. Viết nhánh với năm thông tin tối thiểu

```text
Mã và tên nhánh:
Điểm rẽ: bước hoặc sự kiện liên quan.
Điều kiện: dữ kiện nào làm nhánh áp dụng.
Các bước: chủ thể, hành vi và kết quả cụ thể.
Điểm kết thúc/quay lại: bước nào, trạng thái nào, mục tiêu đã đạt hay chưa.
```

Có thể bổ sung dữ liệu cần giữ, quyền, nguồn quyết định và câu hỏi mở khi tác động lớn. Một nhánh không rõ điểm quay lại thường dẫn đến bỏ bước hoặc lặp xử lý.

### Ba cách kết thúc khác nhau

- **Quay lại một bước:** công việc tiếp tục tại điểm đã chỉ rõ, với điều kiện cần được kiểm tra.
- **Kết thúc lần xử lý chưa đạt mục tiêu:** ví dụ trả bổ sung và chưa có phân công.
- **Tạm dừng vì kết quả chưa rõ:** cần xác minh trước khi kết luận thành công, thất bại hoặc thực hiện lại.

Không gộp “không hợp lệ”, “chưa đủ đầu vào” và “chưa biết kết quả” thành cùng một trạng thái “lỗi”. Chúng có dữ liệu, trách nhiệm và cách tiếp tục khác nhau.

### Quay lại không đồng nghĩa bỏ qua điều kiện trước

Nếu sau bổ sung số tiền cũng thay đổi, việc chỉ quay lại chọn cấp có thể bỏ kiểm tra tiền và chứng từ. Cần đặc tả điểm vào lại cùng quy tắc kiểm tra. Khi dữ kiện chưa xác định định danh, phiên bản hoặc cách đếm nhiều vòng, phải làm rõ trước khi chọn một hành vi gửi lại cụ thể.

Không tự tạo vòng lặp tự động vô hạn. Hạn mức gửi lại, hết thời gian chờ hoặc người xử lý tiếp theo cần căn cứ theo bối cảnh, không đặt tùy ý.

## 5. Tình huống: gửi phiếu để kiểm tra và phân cấp

### 5.1. Quy tắc bắt buộc

Dữ liệu giả lập của mô-đun, số tiền tính bằng đồng Việt Nam:

1. **Trước tiên** kiểm tra số tiền phải là **số nguyên dương**.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không làm tròn phần lẻ hoặc đổi số tiền để cho qua. 0, số âm và số có phần lẻ không đạt điều kiện số nguyên dương. Phiếu 25 triệu thiếu chứng từ chưa được chọn giám đốc. Phiếu đúng 20 triệu đủ chứng từ thuộc giám đốc.

Các giá trị của bài là dữ liệu số; cách chuyển chuỗi nhập có dấu phân cách, danh mục chứng từ, quyền sửa sau phân, ủy quyền và quyết định chấp thuận chi chưa được quy định đầy đủ. Ghi chúng thành câu hỏi riêng, không tự bổ sung chính sách.

### 5.2. Thông tin use case

| Thuộc tính | Nội dung |
|---|---|
| Mã/tên | UC-01 — Gửi phiếu để kiểm tra và phân cấp. |
| Tác nhân chính | Người đề nghị. |
| Mục tiêu | Phiếu đủ điều kiện được phân đến đúng cấp xem xét; nếu chưa đủ, nhận kết quả phù hợp và chưa bị phân công. |
| Sự kiện kích hoạt | Giải pháp nhận yêu cầu gửi phiếu trong phạm vi. |
| Luồng chính chọn để mô tả | Tiền nguyên dương, đủ chứng từ, dưới 20 triệu. |
| Kết quả thành công | Có phân công đúng cấp cùng dữ liệu cần đối chiếu; người gửi nhận kết quả phân công. |
| Điều phải giữ khi không đạt | Không tự đổi dữ liệu để cho qua; không phân cấp phiếu chưa đủ điều kiện; không tuyên bố khoản chi đã được chấp thuận từ kết quả phân công. |
| Câu hỏi ngoài dữ kiện | Kênh/quyền, danh mục chứng từ, gửi lại, lỗi kỹ thuật, sửa phiếu và ủy quyền. |

Việc người gửi nhận một kết quả trả lại vẫn là một hành vi hệ thống đúng. Trong quy ước use case này, mục tiêu phân công thành công chưa đạt với phiếu đó. Cần nói rõ điểm nhìn để tránh dùng chữ “thất bại” như thể phần mềm hoạt động sai.

### 5.3. Luồng chính

| Bước | Chủ thể | Hành vi và kết quả |
|---|---|---|
| 1 | Người đề nghị | Gửi dữ liệu phiếu để được kiểm tra và phân cấp. |
| 2 | Giải pháp | Tiếp nhận dữ liệu thuộc lần gửi đang xét, gồm số tiền và thông tin chứng từ cần kiểm tra. |
| 3 | Giải pháp | Kiểm tra số tiền là số nguyên dương; trong luồng chính điều kiện đạt. Không đạt đi E1. |
| 4 | Giải pháp | Kiểm tra tình trạng chứng từ theo nguồn đã xác nhận; trong luồng chính đủ. Thiếu đi E2. |
| 5 | Giải pháp | Với phiếu đã vượt hai kiểm tra, xác định dưới 20 triệu và chọn trưởng bộ phận. Từ 20 triệu đi A1. |
| 6 | Giải pháp | Tạo phân công đến cấp đã chọn và ghi dữ liệu lần phân đầu, mốc giao cùng liên kết phiếu cần thiết cho phạm vi đo. |
| 7 | Giải pháp | Trả kết quả phân công để người đề nghị biết phiếu đã đến cấp nào; kết thúc lần xử lý thành công. |

Bước 6 mô tả hành vi cần có để đối chiếu, chưa chốt công nghệ lưu trữ hoặc cấu trúc cơ sở dữ liệu. Cần đặc tả nguồn, trường, quyền và cách giữ lịch sử theo bối cảnh.

Mốc bắt đầu xem xét phát sinh khi người được phân thực sự bắt đầu việc xem xét, không phải ngay khi tạo phân công. Nó có thể thuộc một use case hoặc quy trình liên quan; cần liên kết để không mất dữ liệu đo. Luồng UC-01 không giả vờ người duyệt đã bắt đầu hoặc đã chấp thuận ở bước 7.

### 5.4. A1 — Phân giám đốc khi từ 20 triệu

```text
Điểm rẽ: bước 5, sau khi tiền và chứng từ đã đạt.
Điều kiện: số tiền từ 20.000.000 đồng trở lên.
A1.1: Giải pháp chọn giám đốc.
Quay lại: bước 6, tạo phân công đến giám đốc và ghi dữ liệu tương ứng.
Kết quả: hoàn thành cùng mục tiêu phân công đúng cấp.
```

Đúng 20 triệu thuộc A1. Không chạy A1 từ bước 3 chỉ vì thấy số tiền lớn: phiếu thiếu chứng từ vẫn phải đi E2 trước khi chọn cấp.

### 5.5. E1 — Số tiền không nguyên dương

```text
Điểm rẽ: bước 3.
Điều kiện: số tiền không phải số nguyên dương trong dữ liệu số của bài.
E1.1: Giải pháp trả kết quả cho biết số tiền không hợp lệ.
E1.2: Không tự đổi hoặc làm tròn giá trị để tiếp tục.
E1.3: Không chọn cấp, không tạo phân công.
Kết thúc: lần xử lý này chưa đạt mục tiêu phân công.
```

Nếu đồng thời thiếu chứng từ, vẫn xử lý lỗi tiền trước theo quy tắc. Việc sửa đúng dữ liệu cần căn cứ và quyền; bài không cho phép mặc định 0 thành 1 đồng.

### 5.6. E2 — Tiền hợp lệ nhưng thiếu chứng từ

```text
Điểm rẽ: bước 4, tiền đã đạt kiểm tra ở bước 3.
Điều kiện: phiếu thiếu chứng từ.
E2.1: Giải pháp trả phiếu để bổ sung chứng từ theo thông tin có căn cứ.
E2.2: Chưa chọn cấp, không tạo phân công.
Kết thúc: lần xử lý này chưa đạt mục tiêu phân công.
```

Không viết “giám đốc trả bổ sung” trong nhánh này, vì nó đã giả định một cấp được chọn trước. Cách thông báo danh mục cần bổ sung phải dựa trên quy tắc chứng từ được xác nhận, không đoán một tài liệu nào cũng bắt buộc.

Nếu người đề nghị bổ sung và gửi lại, cần làm rõ mã/phiên bản, quyền sửa, kiểm tra lại đầu vào và cách đếm vòng. Có thể đề xuất bắt đầu lại kiểm tra từ tiền để bảo vệ các điều kiện, nhưng phải nhận diện đây là thiết kế luồng gửi lại cần xác nhận trong bối cảnh. Không tự quay về bước 6 chỉ vì lần trước tiền đã đúng.

### 5.7. E3 — Không nhận được kết quả tạo phân công

Đây là tình huống kỹ thuật để đặt câu hỏi, chưa có chính sách xử lý đầy đủ trong dữ kiện:

```text
Điểm liên quan: sau yêu cầu tạo phân công ở bước 6 hoặc khi trả phản hồi bước 7.
Tín hiệu: phía gọi chưa nhận kết quả đủ để biết phân công đã được tạo hay chưa.
Điều đã biết: không nhận phản hồi chưa tự chứng minh chưa tạo phân công.
Cần làm rõ: nguồn tra cứu, mã liên kết, trạng thái chưa rõ, quyền xử lý,
  hành vi gửi lại và cách ngăn tạo nhiều phân công cho cùng lần xử lý.
```

Không gán ngay “thất bại, cứ gửi lại như mới” hoặc “thành công, tiếp tục bình thường”. Cần phối hợp nghiệp vụ, dữ liệu và nhóm hệ thống để đặc tả cách xác minh. Nếu đầu vào vốn chưa đủ điều kiện, lỗi kỹ thuật cũng không cấp quyền bỏ bước kiểm tra hoặc chọn cấp trước chứng từ.

## 6. Dùng bảng đường đi để kiểm tra bao phủ

| Ca | Tiền (đồng) | Chứng từ | Đường đi dự kiến | Kết quả |
|---|---:|---|---|---|
| C1 | `0` | Thiếu | 1–3 → E1. | Tiền không hợp lệ trước, chưa phân cấp. |
| C2 | `-1` | Đủ | 1–3 → E1. | Tiền không hợp lệ, chưa phân cấp. |
| C3 | `1000.5` | Đủ | 1–3 → E1. | Không phải số nguyên, không làm tròn, chưa phân cấp. |
| C4 | `25000000` | Thiếu | 1–4 → E2. | Trả bổ sung trước chọn cấp. |
| C5 | `19999999` | Đủ | 1–7 luồng chính. | Trưởng bộ phận. |
| C6 | `20000000` | Đủ | 1–5 → A1 → 6–7. | Giám đốc. |
| C7 | `1` | Đủ | 1–7 luồng chính. | Trưởng bộ phận. |

Dấu chấm ở `1000.5` là phần thập phân. Một đồng là số nguyên dương dưới ngưỡng; chưa có mức tối thiểu khác trong dữ kiện.

Các ca giúp phát hiện nhánh thiếu, sai thứ tự và đúng ngưỡng. Chúng chưa là kết quả chạy phần mềm. Khi chuyển thành ca kiểm thử, cần bản giải pháp, môi trường, kênh, vai trò, dữ liệu, cách thực hiện và bằng chứng.

Một nhánh thành công có thể được kiểm tra nhiều giá trị. Một ví dụ đúng chưa chứng minh mọi dữ liệu thuộc nhánh đúng. Cần phạm vi kiểm tra phù hợp rủi ro và các kênh liên quan.

## 7. Nối luồng với dữ liệu đo và kết quả vận hành

Trong bài:

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu trong phạm vi đã chốt; sửa lại không xóa sai ban đầu. Mẫu số bằng 0 thì tỷ lệ chưa xác định. Phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

E1/E2 đúng thì không tạo phân công trong lần xử lý, nên không tự gán thời gian chờ duyệt bằng 0 rồi trộn với các phiếu đã giao. Nếu chúng thực tế lọt vào hàng duyệt, đó là sai lệch cần báo, không gọi là phân đúng chỉ vì mức tiền gợi một cấp.

Phiếu đã giao nhưng chưa bắt đầu xem xét cần báo số lượng cùng tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Phiếu đã bắt đầu nhưng thiếu mốc là khoảng trống dữ liệu khác. Mốc quyết định gồm cả xử lý, không thay bắt đầu xem xét.

Chuẩn bị/bổ sung nằm ngoài hàng đợi đã định nghĩa, cần đo riêng nếu mục tiêu liên quan toàn hành trình. Thực thi luồng đúng tạo khả năng đóng góp; giảm chờ còn phụ thuộc tải, năng lực và cách làm của cấp duyệt. Không dùng kiểm tra đường đi để kết luận kết quả vận hành đã đạt.

## 8. Ngoại lệ tích hợp ở những bối cảnh độc lập

### Hoàn tiền gửi lại khi kết quả chưa rõ

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn 300.000 đồng và 200.000 đồng; yêu cầu thứ hai gửi trùng. Nếu hai yêu cầu độc lập đã thành công một lần, bản gửi lại không tạo khoản hoàn mới, tổng hoàn đúng 500.000 đồng, phần giá trị chưa hoàn 400.000 đồng.

Khi không nhận phản hồi của yêu cầu 200.000 đồng, nhánh cần phân biệt “chưa biết kết quả” với “đã thất bại”. Cần nguồn tra cứu, mã yêu cầu và cơ chế xử lý gửi lại được xác nhận. Không tạo thêm yêu cầu độc lập chỉ vì chưa thấy phản hồi; không khử trùng bằng số tiền vì hai yêu cầu khác nhau có thể cùng giá trị.

Có thể mô tả luồng thành công, nhánh gửi lại cùng mã và nhánh xung đột dữ liệu riêng, nhưng phải đủ nguồn cho kết quả từng nhánh. Chi tiết xử lý đồng thời và quyền xác minh là câu hỏi cần phân tích, không được che dưới một bước “xử lý trùng”.

### API giao hàng: thứ tự nhận khác thứ tự xảy ra

Dữ kiện mô-đun yêu cầu đối soát theo mã vận đơn và mã sự kiện khi sự kiện đến sai thứ tự, trùng hoặc thất lạc. Các nhánh cần giữ thời điểm xảy ra/nhận, nhận diện bản gửi trùng và xác định nguồn đối soát sự kiện thiếu.

Không cập nhật lùi trạng thái chỉ vì sự kiện cũ đến sau. Không tự tạo sự kiện bị đoán là thiếu để quay lại luồng chính. Nếu chưa có nguồn xác nhận kỳ vọng, phải giữ câu hỏi chưa rõ và người xử lý phù hợp.

Hai bối cảnh này không dùng ngưỡng duyệt phiếu làm chính sách của mình. Cùng cách mô tả nhánh không có nghĩa dùng chung mã, trạng thái hoặc cách tính tiền.

## 9. Bài thực hành: nhánh đã có tên nhưng chưa có nghĩa

### Đề bài

Dùng nguyên quy tắc duyệt phiếu mục 5. Bản nháp:

```text
Mục tiêu: tự duyệt phiếu đến khi chi được chấp thuận.
Tiền điều kiện: mọi phiếu hợp lệ và đủ giấy.
1. Người đề nghị gửi phiếu.
2. Hệ thống chọn cấp theo tiền: đến 20 triệu trưởng bộ phận, trên 20 triệu giám đốc.
3. Hệ thống kiểm tra chứng từ, nếu thiếu thì cấp đã chọn nhắc bổ sung.
4. Nếu có lỗi, xử lý phù hợp rồi tiếp tục.
5. Hệ thống báo thành công, coi như khoản chi được chấp thuận.
A1. Nếu tiền có phần lẻ, làm tròn rồi quay về bước 2.
A2. Sau bổ sung, quay về bước 5.
E1. Nếu không thấy phản hồi, gửi lại như một phiếu mới để chắc chắn được xử lý.
```

Không có căn cứ cho tự chấp thuận, quy tắc gửi lại, định danh phiên bản hoặc ủy quyền khác trong bài. Kết quả chính cần là phân công đúng khi đủ điều kiện.

Thực hiện:

1. Chỉ ra lỗi mục tiêu, tiền điều kiện, thứ tự, ngưỡng, kết quả và các nhánh.
2. Viết luồng chính cùng A1 phân giám đốc, E1 tiền không hợp lệ và E2 thiếu chứng từ; mỗi nhánh có điểm rẽ, điều kiện, bước và điểm kết thúc/quay lại.
3. Dùng C1–C7 mục 6 để kiểm tra bảng đường đi; ghi rõ điều không được phát sinh ở nhánh chưa đủ điều kiện.
4. Viết các câu hỏi cần xác nhận cho gửi lại sau bổ sung và mất phản hồi, không tự chọn kết quả khi dữ liệu chưa có.
5. Nêu dữ liệu cần để đo chờ và sai cấp; giải thích vì sao báo “thành công” không đủ.
6. Phân biệt bằng chứng rà soát luồng, kiểm tra giải pháp và đánh giá sau sử dụng.

Hãy tự viết luồng trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Lỗi xuyên suốt**

Mục tiêu tự chấp thuận vượt phạm vi cùng quyền chưa được giao. Tiền điều kiện loại mất chính nhánh đầu vào cần kiểm tra. Bước 2 dùng sai ngưỡng tại đúng 20 triệu và chọn cấp trước chứng từ. Bước 3 trả sau phân trái thứ tự. Bước 4 không rõ lỗi, trạng thái hoặc điểm tiếp tục. Bước 5 đánh đồng phân công/thông báo với quyết định chi.

A1 làm tròn trái điều kiện nguyên dương. A2 bỏ kiểm tra lại và tạo một kết quả thành công không có căn cứ. E1 coi không nhận phản hồi là chưa có xử lý rồi tạo mới, có nguy cơ trùng; chưa có nguồn cho hành vi đó.

Đổi tên A1/E1 không sửa được hành vi sai. Phải làm rõ dữ kiện, điều kiện cùng kết quả từng nhánh.

**2. Luồng sửa**

Có thể dùng UC-01 cùng các nhánh mục 5: nhận dữ liệu → kiểm tra tiền → kiểm tra chứng từ → chọn cấp → tạo phân công/ghi dữ liệu → trả kết quả phân công. Luồng chính dưới 20 triệu; A1 từ 20 triệu quay lại tạo phân công cho giám đốc; E1 dừng tiền không hợp lệ; E2 trả bổ sung trước chọn cấp.

C1–C3 đi E1, không đổi/làm tròn và không phân công; C1 kiểm tra tiền trước dù cũng thiếu chứng từ. C4 đi E2, chưa chọn giám đốc. C5/C7 trưởng bộ phận; C6 đúng 20 triệu giám đốc. Không ca nào tự trở thành khoản chi đã chấp thuận chỉ vì phân công thành công.

**3. Câu hỏi mở**

Với gửi lại, hỏi mã/phiên bản nào nhận diện phiếu, ai sửa phần gì, các điều kiện được kiểm tra lại ra sao, lịch sử và cách đếm lần phân trong nhiều vòng thế nào. Phối hợp chủ quy trình, dữ liệu và nhóm hệ thống theo câu hỏi.

Với mất phản hồi, hỏi nguồn nào xác nhận phân công đã tạo, mã nào tra cứu, khi nào được gửi lại, cách nhận diện cùng lần xử lý, xử lý đồng thời và người nhận sai lệch. Không tự tuyên bố chưa tạo phân công hoặc chọn cơ chế gửi mới trước khi có căn cứ. Ghi tác động đến quyết định phát hành và người phụ trách tìm câu trả lời.

**4. Dữ liệu và ba cấp bằng chứng**

Cần mã phiếu, số tiền/chứng từ tại lần phân đầu, cấp phân đầu, mốc giao và bắt đầu xem xét đúng nghĩa, lịch sử cùng phạm vi/kỳ đo. Thông báo “thành công” chưa chứng minh những dữ liệu này đúng hoặc đủ, chưa chứng minh quyết định chi.

Rà soát luồng cho biết các bên đã đối chiếu cách hiểu cùng nguồn trong phạm vi; kiểm tra giải pháp cần bản, môi trường, dữ liệu, kênh và kết quả thực tế; đánh giá sau dùng cần kỳ, số phiếu, mức nền, chỉ số, tải cùng những yếu tố ảnh hưởng. Không dùng một loại thay loại khác.

Một bộ luồng có ích khi người đọc theo được từng đường đến kết quả, biết nơi nào quay lại hoặc dừng và thấy rõ câu hỏi chưa có căn cứ. Sự rõ ràng đó giúp thực hiện cùng kiểm tra đúng, đồng thời tránh biến một nhánh ngắn gọn thành quyền tự quyết chính sách chưa được xác nhận.