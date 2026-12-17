# Chuyển sang thiết bị hoặc cơ sở đối tác khi điểm thực hiện dừng phục vụ

> **Trọng tâm bài học:** Kiểm chứng đúng tham chiếu phiên bản, cặp nhãn đã cho sẵn và quan hệ giữa các mốc ghi nhận của một bản ghi giả lập. **Nguyên tắc cốt lõi:** Giữ nguyên đầu vào, nêu bằng chứng cho từng phép so sánh và không biến kết quả khớp dữ liệu thành kết luận về khả năng phục vụ hay một hành động thực tế.

## Mục tiêu học tập

- Phân biệt bản ghi kiểm chứng nhãn với hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả dịch vụ.
- Đối chiếu chính xác `map_id`, `map_version` và cả hai nhãn với cùng một dòng chuẩn được cung cấp.
- Kiểm chứng riêng thứ tự ba mốc ghi nhận và quan hệ của `linked_at` với khoảng hiệu lực nửa mở.
- Phân loại từng phép đối chiếu thành thỏa, không thỏa hoặc chưa thể kiểm chứng, kèm dữ kiện chứng minh.
- Lập phiếu kết luận có giới hạn bằng chứng mà không sửa đầu vào hoặc tự suy ra nhãn thay thế.

## 1. Phạm vi: kiểm chứng bản ghi hành chính giả lập

Trong chương **Sự cố vận hành** của BUSINESS_DOMAIN_HEALTHCARE, bài học này xem xét một lát cắt dữ liệu rất hẹp: **kiểm chứng nhãn nguồn, nhãn đích thay thế đã cho sẵn và các mốc ghi nhận tương ứng**. Tên bài nêu bối cảnh nghiệp vụ; nội dung không phải hướng dẫn thực hiện việc chuyển sang thiết bị hoặc cơ sở khác.

Toàn bộ mã, thời điểm và bảng ánh xạ dưới đây là dữ liệu học tập do đề bài cung cấp. Các nhãn nguồn và đích là chuỗi ký tự không gắn với thiết bị, cơ sở, năng lực phục vụ hay quan hệ đối tác có thật. Kết quả kiểm chứng chỉ diễn đạt tính nhất quán của một bản ghi trong bộ đề, không xác nhận khả năng thực hiện dịch vụ và không tạo ra quyết định vận hành.

Bài học không mô tả cách dừng hoặc khôi phục hoạt động; không hướng dẫn di chuyển người, bệnh phẩm, hồ sơ hay tệp; không lựa chọn nơi thực hiện; không đánh giá chuyên môn, mức độ ưu tiên chăm sóc, viện phí hay thanh toán; không liên hệ đối tác. Không có hướng dẫn chẩn đoán hoặc điều trị.

Trong bài, các giờ rút gọn chỉ dùng để so sánh tương đối giữa những mốc của cùng bộ dữ liệu đóng băng. Chúng không phải thời điểm của một sự cố, lịch phục vụ hoặc kế hoạch vận hành thực tế.

## 2. Phân biệt các đối tượng để không suy diễn quá phạm vi

Bối cảnh module bao quát đặt lịch, tiếp nhận, lượt khám, chỉ định, kết quả và các phần việc hành chính liên quan. Tuy vậy, bản ghi trong bài **không đại diện** cho bất kỳ đối tượng nào trong số đó.

| Đối tượng | Phân biệt cần giữ trong bài |
|---|---|
| Hồ sơ người bệnh | Không phải nhãn nguồn; không xuất hiện định danh người bệnh trong bộ đề |
| Lịch hẹn | Không phải khoảng hiệu lực của bảng ánh xạ; bài không thay đổi lịch hẹn |
| Lượt khám | Không được suy ra từ một dòng ghi nhận hành chính |
| Chỉ định dịch vụ | Không được tạo, sửa hoặc xác nhận bằng kết quả kiểm chứng nhãn |
| Kết quả dịch vụ | Không phải kết quả kiểm chứng dữ liệu; hai loại kết quả phải được gọi tên riêng |
| Bản ghi kiểm chứng trong bài | Chỉ chứa mã dòng, tham chiếu bảng ánh xạ, hai nhãn và mốc ghi nhận |

Ví dụ, `ALT-X` chỉ là nhãn được ghi trong bộ đề. Việc chuỗi này trùng với ô tương ứng trong bảng chuẩn không chứng minh có một điểm phục vụ sẵn sàng tiếp nhận bất cứ thứ gì. Tương tự, `source_note_at` là lúc một ghi chú giả lập được ghi nhận, không phải bằng chứng xác định thời điểm một sự cố thực tế bắt đầu.

## 3. Bộ dữ liệu chuẩn được cho trước

### 3.1. Quy ước của riêng bài thực hành

Các quy ước sau chỉ phục vụ bài kiểm chứng này, không phải quy định của cơ sở y tế hay một tiêu chuẩn y tế:

1. Mỗi bản ghi cần chỉ rõ `map_id` và `map_version`.
2. Tra cứu bằng đúng cặp định danh đó trong bảng chuẩn bên dưới, không dùng dòng có nhãn gần giống.
3. Hai chuỗi `source_tag` và `alternative_tag` phải khớp chính xác với dòng chuẩn được tham chiếu.
4. Mọi thời điểm đều có đủ ngày, giờ, giây và độ lệch múi giờ `+07:00`.
5. Thứ tự mốc ghi nhận là `source_note_at ≤ linked_at ≤ checked_at`; hai mốc bằng nhau được chấp nhận trong bộ đề.
6. `linked_at` thuộc khoảng `[valid_from, valid_until)`: bao gồm mốc đầu, không bao gồm mốc cuối.
7. Khoảng hiệu lực trên là của **phiên bản dữ liệu ánh xạ**, không phải giờ làm việc, khung lịch hẹn, thời gian phục vụ hay thời gian sự cố.

Không có quy tắc tìm “đích tốt hơn”, chọn nhãn thay thế khác hoặc xử lý một tình huống ngoài bảng chuẩn. Thiếu dữ liệu thì ghi nhận là chưa kiểm chứng được, không tự bổ sung giả định.

### 3.2. Bảng ánh xạ đóng băng của đề bài

| map_id | map_version | source_tag | alternative_tag | valid_from | valid_until |
|---|---|---|---|---|---|
| MAP-A | V1 | SRC-A | ALT-X | 2026-01-15T09:00:00+07:00 | 2026-01-15T10:00:00+07:00 |
| MAP-A | V2 | SRC-A | ALT-X | 2026-01-15T10:00:00+07:00 | 2026-01-15T11:00:00+07:00 |
| MAP-B | V1 | SRC-B | ALT-Y | 2026-01-15T09:00:00+07:00 | 2026-01-15T11:00:00+07:00 |

`V1` và `V2` của `MAP-A` cố ý có cùng cặp nhãn. Nhờ vậy, người học thấy rằng **đúng cặp nhãn chưa đủ**: tham chiếu phiên bản và mốc ghi nhận cũng phải phù hợp. Không được bỏ `map_version` chỉ vì hai ô nhãn giống nhau.

Bảng này là toàn bộ dữ kiện chuẩn của bài. Không có quy tắc ngầm rằng mọi nhãn nguồn đều có nhãn đích, các dòng có thể thay thế cho nhau hoặc nhãn đích thể hiện loại hình cơ sở.

### 3.3. Từ điển trường

| Trường | Ý nghĩa trong bộ đề | Điều không được suy ra |
|---|---|---|
| `record_id` | Mã phân biệt dòng thực hành | Không phải mã người bệnh, lịch hẹn hay lượt khám |
| `map_id`, `map_version` | Tham chiếu đúng dòng chuẩn | Không phải mức phê duyệt hay lệnh nghiệp vụ |
| `source_tag` | Chuỗi nhãn nguồn đang được đối chiếu | Không biểu thị tình trạng hoặc thông số thiết bị |
| `alternative_tag` | Chuỗi nhãn đích thay thế đã ghi sẵn | Không phải đề xuất chọn nơi thực hiện |
| `source_note_at` | Mốc ghi nhận một ghi chú giả lập về nguồn | Không xác lập thời điểm bắt đầu sự cố thật |
| `linked_at` | Mốc ghi nhận cặp nhãn trong dữ liệu giả lập | Không xác nhận một hành động ngoài dữ liệu đã diễn ra |
| `checked_at` | Mốc ghi nhận việc kiểm chứng trong bộ đề | Không phải thời điểm xác nhận năng lực phục vụ |

## 4. Cách đọc và kiểm chứng một bản ghi

### 4.1. Đủ dữ kiện trước khi so sánh

Một dòng thiếu `map_version` không thể được đánh giá là khớp hoàn toàn dù hai nhãn có trong bảng. Một mốc thiếu độ lệch múi giờ cũng không đủ để kết luận thứ tự thời gian theo quy ước của bài.

Vì thế, cần phân biệt hai kết quả:

- **Chưa kiểm chứng được**: thiếu hoặc không đọc được dữ kiện cần thiết; chưa đủ cơ sở cho một phép so sánh.
- **Có sai lệch**: dữ kiện đọc được nhưng không thỏa một quy tắc cụ thể, chẳng hạn hai nhãn không khớp với dòng chuẩn đã tham chiếu.

Một dòng có thể đồng thời thiếu một trường và có sai lệch ở trường khác. Khi đó, liệt kê các vấn đề quan sát được; không dùng một nhãn tổng quát để che mất bằng chứng.

### 4.2. Đúng tham chiếu, đúng cặp nhãn

Với tham chiếu `MAP-A / V1`, đối tượng so sánh là đúng dòng đầu của bảng chuẩn. Không đối chiếu `source_tag` ở dòng đầu rồi lấy `alternative_tag` từ dòng `MAP-B / V1`.

Đây là lỗi dễ gặp khi người học nhìn các cột riêng lẻ: `SRC-A` có trong bảng và `ALT-Y` cũng có trong bảng, nhưng **cặp `SRC-A → ALT-Y` không khớp dòng `MAP-A / V1`**. Sự tồn tại của từng nhãn không chứng minh sự tồn tại của cặp nhãn.

Nếu bản ghi dùng `MAP-Z / V1`, bảng đề không có tham chiếu đó. Kết luận đúng là không tìm thấy tham chiếu để kiểm chứng. Không lấy nhãn gần giống hoặc phiên bản khác làm căn cứ thay thế.

### 4.3. Kiểm chứng mốc thời gian

Đối với một dòng đủ dữ kiện, có hai phép đối chiếu độc lập:

- **Thứ tự ghi nhận:** `source_note_at ≤ linked_at ≤ checked_at`.
- **Hiệu lực phiên bản:** `valid_from ≤ linked_at < valid_until` đối với dòng chuẩn đã tham chiếu.

Một dòng có thể thỏa phép thứ nhất nhưng không thỏa phép thứ hai. Ví dụ, ba mốc 09:58, 10:00 và 10:02 theo đúng thứ tự, nhưng `linked_at = 10:00:00` không thuộc khoảng của `MAP-A / V1` vì mốc cuối bị loại trừ.

Không áp thêm điều kiện `checked_at < valid_until`. Đề chỉ quy định mốc `linked_at` phải nằm trong khoảng hiệu lực. Việc kiểm chứng được ghi nhận sau mốc cuối không tự làm bản ghi sai.

### 4.4. Kết luận chỉ có ý nghĩa dữ liệu

Có thể diễn đạt kết luận bằng ba trạng thái đọc hiểu sau:

| Kết luận | Ý nghĩa hẹp |
|---|---|
| Khớp bộ quy tắc của đề | Tham chiếu, cặp nhãn và các mốc đều thỏa các phép đối chiếu được nêu |
| Có sai lệch dữ liệu | Ít nhất một phép đối chiếu xác định được đã không thỏa |
| Chưa kiểm chứng đầy đủ | Còn thiếu hoặc không đọc được dữ kiện cần thiết |

Đây không phải ba trạng thái của dịch vụ y tế, không phải quyết định chấp thuận hoặc từ chối và không phải chỉ thị chuyển sang một đích khác.

## 5. Luồng kiểm chứng dữ liệu

```mermaid
flowchart TD
    A[Đọc bản ghi giả lập đã cho] --> B[Đối chiếu sự hiện diện của các trường]
    B --> C[Đối chiếu tham chiếu với bảng chuẩn]
    C --> D[So sánh cặp nhãn khi có đủ căn cứ]
    D --> E[So sánh mốc ghi nhận khi đọc được thời gian]
    E --> F[Ghi kết quả từng phép kiểm chứng và bằng chứng]
    F --> G[Kết luận về tính nhất quán của bản ghi]
```

Sơ đồ dừng ở kết luận dữ liệu. Không có nhánh chọn thiết bị, chọn đối tác, phân bổ công việc hoặc thực hiện tác vụ ngoài bộ đề. Trường nào không đủ căn cứ so sánh được ghi rõ là chưa kiểm chứng, thay vì được coi mặc định là đúng.

## 6. Sản phẩm mẫu: tình huống xuyên suốt

### 6.1. Đề bài

Cho bảng chuẩn tại mục 3 và sáu bản ghi giả lập sau. Các giờ rút gọn trong bảng đều thuộc ngày **2026-01-15**, độ lệch **+07:00**, và có giây bằng `00`, trừ khi ghi khác.

| record_id | Tham chiếu | source_tag | alternative_tag | source_note_at | linked_at | checked_at |
|---|---|---|---|---|---|---|
| R-01 | MAP-A / V1 | SRC-A | ALT-X | 09:05 | 09:10 | 09:12 |
| R-02 | MAP-A / V1 | SRC-A | ALT-Y | 09:15 | 09:20 | 09:25 |
| R-03 | MAP-A / V1 | SRC-A | ALT-X | 09:58 | 10:00 | 10:02 |
| R-04 | MAP-B / V1 | SRC-B | ALT-Y | 09:40 | 09:35 | 09:45 |
| R-05 | MAP-A / chưa có phiên bản | SRC-A | ALT-X | 10:10 | 10:12 | 10:15 |
| R-06 | MAP-B / V1 | SRC-B | ALT-Y | 10:50 | 10:55 | 11:05 |

Nhiệm vụ học tập:

1. Nêu phép đối chiếu nào có thể thực hiện cho từng dòng.
2. Với mỗi sai lệch, ghi nguyên dữ kiện quan sát được và quy tắc liên quan.
3. Phân biệt thiếu căn cứ với dữ kiện chắc chắn không khớp.
4. Không sửa dữ liệu đầu vào và không đề xuất nhãn đích thay thế.

### 6.2. Mẫu ghi kết quả kiểm chứng

| Mục | Nội dung cần ghi |
|---|---|
| Bản ghi được xem | `record_id` và dữ kiện của chính dòng đó |
| Căn cứ đối chiếu | `map_id`, `map_version` và quy ước của đề |
| Tham chiếu | Tìm thấy đúng dòng chuẩn, không tìm thấy, hoặc chưa đủ dữ kiện |
| Cặp nhãn | Khớp, không khớp, hoặc chưa thể đối chiếu |
| Thứ tự mốc | Thỏa, không thỏa, hoặc chưa thể đối chiếu |
| Hiệu lực phiên bản | Thỏa, không thỏa, hoặc chưa thể đối chiếu |
| Diễn giải | Bằng chứng ngắn gọn, không suy diễn nguyên nhân hoặc hành động |

Mẫu này không yêu cầu thêm thông tin người bệnh. Không cần mở hồ sơ, tìm lịch hẹn hoặc đọc kết quả dịch vụ để hoàn thành bài.

### 6.3. Phần tự đối chiếu

- **R-01:** Tham chiếu `MAP-A / V1` tồn tại; cặp nhãn khớp; `09:05 ≤ 09:10 ≤ 09:12`; `09:10` thuộc khoảng `[09:00, 10:00)`. Kết luận: khớp bộ quy tắc của đề.
- **R-02:** Tham chiếu tồn tại; mốc ghi nhận thỏa quy ước; `alternative_tag = ALT-Y` không khớp giá trị của dòng chuẩn `MAP-A / V1`. Kết luận: có sai lệch cặp nhãn. Không có căn cứ nói vì sao giá trị đó xuất hiện hoặc việc gì đã diễn ra ngoài dữ liệu.
- **R-03:** Cặp nhãn khớp và các mốc có thứ tự đúng. Tuy nhiên, `linked_at = 10:00:00` bằng `valid_until` của `MAP-A / V1`, nên không thuộc khoảng hiệu lực phiên bản đó. Kết luận: có sai lệch hiệu lực phiên bản. Không tự đổi sang `V2` chỉ để phép kiểm chứng trở thành khớp.
- **R-04:** Tham chiếu và cặp nhãn khớp, `09:35` nằm trong khoảng hiệu lực. Nhưng `linked_at = 09:35` sớm hơn `source_note_at = 09:40`. Kết luận: có sai lệch thứ tự mốc ghi nhận theo quy ước của đề, không phải bằng chứng đủ để kết luận nguyên nhân.
- **R-05:** Thiếu `map_version`; chưa xác định được dòng chuẩn phải đối chiếu. Có thể xác nhận ba mốc đang có theo thứ tự `10:10 ≤ 10:12 ≤ 10:15`, nhưng chưa kiểm chứng được cặp nhãn và hiệu lực theo đúng tham chiếu. Kết luận: chưa kiểm chứng đầy đủ. Không suy ra `V2` từ giờ ghi nhận.
- **R-06:** Tham chiếu và cặp nhãn khớp; thứ tự `10:50 ≤ 10:55 ≤ 11:05` đúng; `linked_at = 10:55` nằm trong khoảng `[09:00, 11:00)`. Kết luận: khớp bộ quy tắc của đề. `checked_at = 11:05` không vi phạm điều kiện nào đã cho.

Điểm cốt lõi của tình huống là không gộp mọi phép kiểm chứng thành một câu “đã chuyển thành công”. Không dòng nào, kể cả R-01 và R-06, cung cấp bằng chứng cho câu đó.

### 6.4. Sản phẩm đầu ra hoàn chỉnh và lựa chọn thiết kế

Đầu vào là bảng chuẩn mục 3 và sáu dòng tại mục 6.1. Sau khi đối chiếu theo mục 4, phiếu tổng hợp cuối cùng phải giữ riêng kết quả từng phép kiểm chứng:

| Dòng | Tham chiếu | Cặp nhãn | Thứ tự ba mốc | Hiệu lực tại `linked_at` | Kết luận dữ liệu |
|---|---|---|---|---|---|
| R-01 | Tìm thấy | Khớp | Thỏa | Thỏa | Khớp bộ quy tắc |
| R-02 | Tìm thấy | Không khớp | Thỏa | Thỏa | Sai lệch cặp nhãn |
| R-03 | Tìm thấy | Khớp | Thỏa | Không thỏa | Sai lệch hiệu lực phiên bản |
| R-04 | Tìm thấy | Khớp | Không thỏa | Thỏa | Sai lệch thứ tự mốc |
| R-05 | Thiếu phiên bản | Chưa thể đối chiếu | Thỏa | Chưa thể đối chiếu | Chưa kiểm chứng đầy đủ |
| R-06 | Tìm thấy | Khớp | Thỏa | Thỏa | Khớp bộ quy tắc |

Phiếu này đi cùng phần bằng chứng từng dòng tại mục 6.3, không thay thế bằng một kết luận chung cho cả sáu dòng. Các tiêu chí nghiệm thu dưới đây kiểm tra **sản phẩm học tập**, không phê duyệt hoạt động thực tế:

| Given — dữ kiện đã cho | When — phép đối chiếu | Then — đầu ra cần có |
|---|---|---|
| R-02 tham chiếu `MAP-A / V1`, ghi `ALT-Y` | So cả cặp nhãn với đúng dòng chuẩn | Ghi sai lệch nhãn đích, giữ nguyên `ALT-Y` trong đầu vào |
| R-03 có `linked_at` bằng `valid_until` của V1 | Áp dụng khoảng `[valid_from, valid_until)` | Ghi không thỏa hiệu lực, không tự đổi phiên bản |
| R-05 không có `map_version` | Tách phép tra cứu khỏi phép so thứ tự mốc | Ghi hai phép phụ thuộc tham chiếu là chưa thể đối chiếu, vẫn ghi thứ tự mốc thỏa |
| R-06 kiểm chứng sau mốc cuối của phiên bản | Chỉ đối chiếu khoảng với `linked_at` | Ghi thỏa hiệu lực, không bổ sung điều kiện cho `checked_at` |

Ba điểm phân tích thiết kế:

1. **Tham chiếu ghép:** Giữ cả mã bảng và phiên bản vì hai phiên bản có thể cùng cặp nhãn nhưng khác khoảng hiệu lực. Chọn phiên bản từ giờ ghi nhận sẽ thay đổi dữ kiện cần kiểm chứng.
2. **Kết quả theo từng phép:** Một ô chưa thể đối chiếu không xóa kết quả chắc chắn ở ô khác. Nhánh ngoại lệ R-05 vẫn cho phép kiểm chứng thứ tự mốc dù thiếu phiên bản.
3. **Bằng chứng tách khỏi suy luận:** Mỗi kết luận trỏ về giá trị và quy ước cụ thể; mẫu đầu ra không có ô đánh giá nơi phục vụ, năng lực hay hành động tiếp theo. Điều đó ngăn diễn giải vượt quá dữ liệu được cung cấp.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| “Hai nhãn đều có trong bảng nên cặp này đúng” | Bỏ qua quan hệ của đúng dòng tham chiếu, khiến cặp ghép từ hai dòng bị đánh giá nhầm là khớp | So đồng thời hai nhãn với `MAP-A / V1`; R-02 phải ghi sai lệch cặp nhãn |
| “Nhãn giống nhau nên không cần phiên bản” | V1 và V2 có khoảng hiệu lực khác nhau; bỏ phiên bản làm mất căn cứ kiểm chứng hiệu lực | Với R-05, ghi “Chưa kiểm chứng đầy đủ vì thiếu phiên bản”, không đoán V2 |
| “10:00 thuộc khoảng kết thúc lúc 10:00” | Nhầm khoảng nửa mở thành khoảng đóng, dẫn đến bỏ sót biên sai tại R-03 | Ghi rõ `linked_at = valid_until` nên không thuộc khoảng của V1 |
| “Kiểm chứng lúc 11:05 là muộn nên dòng sai” | Tự áp giới hạn cho `checked_at` mà đề không có, làm R-06 bị đánh giá sai | Đối chiếu `linked_at` với khoảng hiệu lực; kiểm tra `checked_at` chỉ trong quan hệ thứ tự đã cho |
| “Đúng bản ghi nghĩa là đích đã sẵn sàng” | Gán khả năng thực hiện cho nhãn chuỗi dù dữ liệu không có thuộc tính đó; kết luận vượt bằng chứng | Đổi thành “Bản ghi khớp các quy tắc hành chính đã cho”, không xác nhận năng lực phục vụ |
| “Thấy sai thì tự đổi nhãn hoặc phiên bản” | Làm mất dữ kiện gốc và che sai lệch cần mô tả | Giữ nguyên đầu vào, ghi rõ trường không khớp và dòng chuẩn dùng đối chiếu, như R-02 và R-03 |
| “Thiếu dữ liệu nghĩa là thực tế chắc chắn sai” | Đồng nhất thiếu căn cứ với quan sát được mâu thuẫn, làm mất khả năng phân biệt kết quả kiểm chứng | Viết “Chưa đủ dữ kiện để hoàn tất phép đối chiếu”; ở R-05 vẫn ghi riêng thứ tự mốc thỏa |

Không dùng kết quả kiểm chứng để suy đoán nguyên nhân ngừng phục vụ. Hai bản ghi có cùng sai lệch thời gian chưa chứng minh chúng có cùng nguyên nhân. Tương tự, việc chưa tìm thấy tham chiếu chỉ nói về bảng chuẩn đang được cung cấp, không nói về mọi dữ liệu có thể tồn tại ở nơi khác.

## Bài thực hành

Dùng nguyên bảng chuẩn mục 3; không thêm quy tắc và không sửa đầu vào. Mọi mốc dưới đây thuộc ngày **2026-01-15**, độ lệch **+07:00**, giây `00`.

| record_id | Tham chiếu | source_tag | alternative_tag | source_note_at | linked_at | checked_at |
|---|---|---|---|---|---|---|
| X-01 | MAP-A / V2 | SRC-A | ALT-X | 09:59 | 10:00 | 10:03 |
| X-02 | MAP-B / V1 | SRC-A | ALT-Y | 09:10 | 09:15 | 09:18 |
| X-03 | MAP-Z / V1 | SRC-A | ALT-X | 09:10 | 09:15 | 09:18 |
| X-04 | MAP-B / V1 | SRC-B | ALT-Y | 10:20 | 10:25 | 10:24 |

Mỗi bài dưới đây dùng riêng một dòng đã cho, không phụ thuộc đáp án bài trước. Không chọn nhãn khác và không sửa dữ kiện để làm kết quả trở thành khớp.

### Bài 1 — Đọc biên đầu của phiên bản

Dùng X-01 và dòng chuẩn `MAP-A / V2`. Xuất một kết luận tối đa ba câu, gồm kết quả cặp nhãn, thứ tự mốc và hiệu lực; nêu riêng vì sao `linked_at` bằng `valid_from` vẫn thỏa. Không tự thêm ràng buộc cho `source_note_at`.

### Bài 2 — Phát hiện cặp nhãn ghép sai dòng

Dùng X-02 và đúng tham chiếu `MAP-B / V1`. Xuất bốn kết quả: tham chiếu, cặp nhãn, thứ tự mốc và hiệu lực; kèm một câu chỉ rõ giá trị nào không khớp. Giải thích vì sao sự hiện diện của `SRC-A` ở một dòng chuẩn khác không làm X-02 khớp.

### Bài 3 — Không tìm thấy tham chiếu

Dùng X-03 và toàn bộ bảng chuẩn đóng băng. Lập bảng hai cột “Phép kiểm chứng” và “Kết quả/bằng chứng” cho tra cứu tham chiếu, cặp nhãn, thứ tự mốc và hiệu lực. Nêu phép nào vẫn làm được và phép nào chưa thể làm; không tự thêm `MAP-Z` vào bảng chuẩn.

### Bài 4 — Lập phiếu tổng hợp khi có một sai lệch

Dùng X-04, mẫu tại mục 6.2 và bảng chuẩn. Viết một phiếu đầy đủ bảy mục của mẫu, giữ nguyên mọi giá trị đầu vào; gắn bằng chứng với từng kết quả. Kết thúc bằng một câu giới hạn ý nghĩa của phiếu, không suy ra nguyên nhân hay hành động thực tế.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1 — X-01:** Khớp các quy tắc: đúng tham chiếu, đúng cặp nhãn và `09:59 ≤ 10:00 ≤ 10:03`. `linked_at = 10:00` bằng mốc đầu của V2 nên được bao gồm. Đề không yêu cầu `source_note_at` nằm trong khoảng hiệu lực của phiên bản; kết luận chỉ về dữ liệu.

**Bài 2 — X-02:** Tìm thấy tham chiếu; cặp nhãn không khớp vì `source_tag = SRC-A`, trong khi dòng `MAP-B / V1` ghi `SRC-B`. Thứ tự `09:10 ≤ 09:15 ≤ 09:18` và hiệu lực tại `09:15` đều thỏa. `SRC-A` thuộc một dòng chuẩn khác nên không thể ghép với nhãn của `MAP-B / V1` để kết luận khớp; không sửa đầu vào.

**Bài 3 — X-03:**

| Phép kiểm chứng | Kết quả/bằng chứng |
|---|---|
| Tra cứu tham chiếu | Không tìm thấy `MAP-Z / V1` trong bảng đề |
| Cặp nhãn | Chưa thể đối chiếu, vì không có dòng chuẩn được tham chiếu |
| Thứ tự mốc | Thỏa: `09:10 ≤ 09:15 ≤ 09:18` |
| Hiệu lực phiên bản | Chưa thể đối chiếu, vì chưa có khoảng hiệu lực tương ứng |

Kết luận chưa kiểm chứng đầy đủ, không kết luận cặp nhãn chắc chắn sai. Dữ kiện mốc vẫn có thể so thứ tự mà không cần một dòng chuẩn tìm thấy.

**Bài 4 — X-04:**

| Mục | Nội dung phiếu |
|---|---|
| Bản ghi được xem | X-04; `MAP-B / V1`; `SRC-B`; `ALT-Y`; các mốc `10:20`, `10:25`, `10:24` theo quy ước ngày/giờ đã cho |
| Căn cứ đối chiếu | `MAP-B / V1`, các quy ước tại mục 3.1 |
| Tham chiếu | Tìm thấy đúng dòng chuẩn |
| Cặp nhãn | Khớp cả `SRC-B` và `ALT-Y` với cùng dòng chuẩn |
| Thứ tự mốc | Không thỏa: `checked_at = 10:24` sớm hơn `linked_at = 10:25` |
| Hiệu lực phiên bản | Thỏa: `09:00 ≤ 10:25 < 11:00` |
| Diễn giải | Có sai lệch thứ tự mốc; giữ nguyên giá trị đầu vào |

Phiếu chỉ mô tả tính nhất quán dữ liệu, không xác định nguyên nhân hoặc chứng minh một hoạt động thực tế đã xảy ra.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao R-03 không được tự đổi sang V2 dù cặp nhãn của V1 và V2 giống nhau?
2. Trường hợp thiếu phiên bản khác gì trường hợp ghi một phiên bản không có trong bảng chuẩn?
3. Một dòng khớp mọi quy tắc có chứng minh việc thực hiện dịch vụ ở nơi khác đã diễn ra không?
4. Vì sao mốc kiểm chứng sau `valid_until` chưa chắc là sai?
5. Có cần đọc hồ sơ người bệnh hay thông tin viện phí để giải các bài tập này không?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Vì cần kiểm chứng tham chiếu được ghi trong đầu vào. Đổi R-03 sang V2 sẽ che việc mốc bằng `valid_until` của V1, chứ không giải thích trung thực dữ kiện gốc.
2. Thiếu phiên bản là thiếu một phần khóa tra cứu; ghi một phiên bản không có trong bảng là khóa đã được ghi nhưng không tìm thấy. Cả hai đều chưa đủ căn cứ so cặp nhãn và hiệu lực, nhưng phải mô tả đúng loại vấn đề thay vì gộp chung là sai nhãn.
3. Không. Bản ghi chỉ chứng minh các chuỗi và mốc thỏa quy ước đề; không chứa bằng chứng về năng lực phục vụ hay việc thực hiện dịch vụ ở nơi khác.
4. Vì điều kiện khoảng hiệu lực áp cho `linked_at`, không áp cho `checked_at`. Mốc kiểm chứng còn phải thỏa quan hệ thứ tự đã nêu; không được thêm hạn cuối riêng mà đề không có.
5. Không. Mọi căn cứ cần thiết nằm trong bộ đề; hồ sơ người bệnh và viện phí không thuộc đối tượng kiểm chứng. Mở rộng sang các dữ liệu đó vừa không giúp giải phép đối chiếu này vừa vượt phạm vi bài.

</details>

## Checklist trước khi xuất bản

- [ ] Giữ nguyên H1 và nêu rõ bài chỉ kiểm chứng dữ liệu nhãn giả lập, không hướng dẫn chuyển hoạt động thực tế.
- [ ] Đối chiếu từng dòng bằng cả `map_id` và `map_version`, không suy phiên bản từ giờ ghi nhận.
- [ ] So cả hai nhãn trên cùng dòng chuẩn, không ghép các ô từ nhiều dòng.
- [ ] Đọc đủ ngày, giờ, giây và `+07:00` theo quy ước trước khi so thời gian.
- [ ] Ghi riêng kết quả `source_note_at ≤ linked_at ≤ checked_at`.
- [ ] Kiểm tra biên đầu được gồm và biên cuối bị loại trừ đối với `linked_at`.
- [ ] Không tự áp điều kiện `checked_at < valid_until` hoặc buộc `source_note_at` vào khoảng hiệu lực.
- [ ] Tách thiếu trường, không tìm thấy tham chiếu và dữ kiện chắc chắn không khớp; ghi những phép vẫn kiểm chứng được.
- [ ] Giữ nguyên dữ kiện đầu vào và gắn mỗi sai lệch với giá trị cụ thể cùng quy ước liên quan.
- [ ] Không thêm nhãn đích, lựa chọn thực tế, dữ liệu người bệnh, thanh toán hoặc xác nhận khả năng phục vụ vào đầu ra.

## 7. Tổng kết

Một bản ghi trong bối cảnh ngừng phục vụ cần được đọc đúng mức bằng chứng mà nó chứa. Trong bài này, mức bằng chứng đó chỉ gồm **tham chiếu phiên bản, cặp nhãn hành chính đã cho sẵn và mốc ghi nhận giả lập**.

Kết luận tốt nêu được dòng chuẩn nào được dùng, phép so sánh nào đã thực hiện, sai lệch nằm ở đâu và điều gì chưa thể xác minh. Kết luận không biến một phép đối chiếu nhãn thành sự xác nhận khả năng phục vụ, một quyết định lựa chọn hay một hành động thực tế.

## Tài liệu tham khảo

Các nguồn dưới đây chỉ hỗ trợ cách đọc ánh xạ, phiên bản và mốc dữ liệu trong bối cảnh thông tin y tế. Bảng ánh xạ, thứ tự ba mốc và khoảng nửa mở là quy ước riêng của đề, không phải quy tắc nghiệp vụ được các nguồn này quy định; bài không phải một triển khai FHIR.

1. [HL7 FHIR R4 — ConceptMap, Scope and Usage và Resource Content](https://hl7.org/fhir/R4/conceptmap.html): Tra cứu quan hệ ánh xạ có hướng, ngữ cảnh sử dụng và trường phiên bản; không suy ánh xạ đảo hoặc quan hệ thực tế từ hai nhãn trong bài.
2. [HL7 FHIR R4 — Provenance, Boundaries and Relationships và Resource Content](https://hl7.org/fhir/R4/provenance.html): Tra cứu tham chiếu phiên bản và sự phân biệt mốc hoạt động với mốc ghi nhận; không đồng nhất các mốc giả lập của bài với thời điểm sự cố thực tế.
3. [IETF RFC 3339 — Date and Time on the Internet: Timestamps, mục 5.6](https://www.rfc-editor.org/rfc/rfc3339.html): Tra cứu cách biểu diễn ngày giờ có độ lệch UTC. RFC mô tả thời điểm, không quy định khoảng hiệu lực nửa mở của bảng ánh xạ trong đề.
