# Thiết kế kiểm thử theo quy tắc, giá trị biên và tình huống ngoại lệ

Một quyết định có thể trả đúng kết quả ở vài ví dụ quen thuộc nhưng vẫn sai ngay tại ngưỡng, áp dụng quy tắc theo sai thứ tự hoặc phát sinh tác động không được phép trước khi báo lỗi. Vì vậy, kiểm thử quyết định cần trả lời ba câu hỏi: kết quả phải là gì, vì sao kết quả đó đúng và điều gì tuyệt đối không được xảy ra trong quá trình xử lý.

Trong Business Analysis, BA giúp biến quy tắc thành những tình huống có thể kiểm chứng, thống nhất kết quả mong đợi với người có trách nhiệm nghiệp vụ và giữ liên kết giữa quy tắc, mô hình quyết định, ca kiểm thử và bằng chứng thực thi. Công việc này hỗ trợ đặc tả yêu cầu, mô hình BPMN/DMN và nghiệm thu thay đổi; nó không dừng ở việc xem một bảng quyết định có chạy được hay không.

Bài học sử dụng tình huống duyệt phiếu giả lập làm ví dụ chính. Những mã kết quả, cấu trúc dữ liệu, nhật ký và số liệu bổ sung trong bài là thiết kế học tập, không phải chính sách hay giao diện đã được xác nhận của một tổ chức.

## 1. Chốt cơ sở phán định trước khi tạo dữ liệu kiểm thử

Cơ sở phán định, thường gọi là test oracle, là căn cứ để kết luận một kết quả đúng hay sai. Nếu chỉ lấy kết quả hiện tại của hệ thống làm đáp án, nhóm có thể biến một lỗi lâu năm thành hành vi được chấp nhận.

Với tình huống của bài, các quy tắc đã được cung cấp là:

| Mã | Quy tắc đã xác nhận | Hệ quả cần kiểm tra |
|---|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương | Số tiền không đạt điều kiện không được đi tiếp đến quyết định cấp duyệt |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt | Không chọn cấp cho phiếu đang thiếu chứng từ, dù số tiền nằm ở phía nào của ngưỡng |
| R3 | Phiếu hợp lệ, đủ chứng từ, có số tiền dưới 20.000.000 đồng do trưởng bộ phận duyệt | Ngưỡng trên của nhánh này không bao gồm 20.000.000 |
| R4 | Phiếu hợp lệ, đủ chứng từ, có số tiền từ 20.000.000 đồng do giám đốc duyệt | Giá trị đúng bằng 20.000.000 thuộc nhánh giám đốc |

Dữ liệu phải được đo bằng đồng Việt Nam. Việc đổi đơn vị đầu vào, danh sách chứng từ cụ thể, người được ủy quyền, thời hạn xử lý hay giới hạn số tiền tối đa chưa được cung cấp. Không tự thêm những nội dung đó vào đáp án kiểm thử.

Cần tách ba loại phát biểu trong hồ sơ:

- **Quy tắc đã xác nhận:** căn cứ trực tiếp để xác định kết quả nghiệp vụ.
- **Giả định để chạy ví dụ:** lựa chọn biểu diễn dữ liệu hoặc kỹ thuật, phải được ghi rõ.
- **Điểm chưa rõ:** chưa đủ căn cứ để kết luận hệ thống phải làm gì; cần người có thẩm quyền nghiệp vụ hoặc chủ giao diện làm rõ.

Ví dụ, “thiếu chứng từ” là trạng thái đã có quy tắc xử lý. “Nguồn chứng từ bị lỗi nên chưa biết đủ hay thiếu” là một tình huống khác. Không được tự đồng nhất hai trạng thái chỉ để bảng kiểm thử có một đáp án.

## 2. Từ quy tắc đến luồng kiểm tra có thứ tự

Có thể diễn đạt luồng nghiệp vụ chính như sau:

```mermaid
flowchart TD
    A[Nhận phiếu] --> B{Số tiền là số nguyên dương?}
    B -- Không --> C[Dừng: số tiền không hợp lệ]
    B -- Có --> D{Đủ chứng từ?}
    D -- Thiếu --> E[Trả lại để bổ sung]
    D -- Đủ --> F{Số tiền dưới 20 triệu đồng?}
    F -- Có --> G[Trưởng bộ phận]
    F -- Không --> H[Giám đốc]
```

Sơ đồ chỉ mô tả miền đã biết: số tiền được kiểm tra và tình trạng chứng từ đã xác định là đủ hoặc thiếu. Nhánh chưa xác minh được chứng từ cần đặc tả bổ sung; không được mặc nhiên đưa vào nhánh “Đủ”.

Để viết ca kiểm thử rõ ràng, bài học dùng hợp đồng kết quả giả lập:

| Mã kết quả minh họa | Ý nghĩa | Cấp duyệt trong kết quả |
|---|---|---|
| `INVALID_AMOUNT` | Số tiền không phải số nguyên dương | `null` |
| `SUPPLEMENT_REQUIRED` | Số tiền hợp lệ, thiếu chứng từ, cần bổ sung | `null` |
| `ROUTED` | Đã chọn cấp cho phiếu hợp lệ và đủ chứng từ | `HEAD` hoặc `DIRECTOR` |

Trong hợp đồng này, `HEAD` biểu diễn trưởng bộ phận; `DIRECTOR` biểu diễn giám đốc. `null` có nghĩa chưa chọn cấp. Đây là quy ước của bài tập, không khẳng định hệ thống thực tế phải dùng những mã này.

Một điều kiện bất biến quan trọng là:

```text
Có cấp duyệt
    => số tiền là số nguyên dương
    và chứng từ đã được xác định là đủ.
```

Chiều ngược lại cũng cần được kiểm tra trong miền đã xác định: phiếu có số tiền nguyên dương và đủ chứng từ phải nhận đúng một trong hai cấp, theo ngưỡng đã cho. Một kết quả rỗng không phải kết quả đúng chỉ vì nó chưa chọn sai người.

### Kiểm tra cả kết quả và dấu vết xử lý

Kết quả cuối `SUPPLEMENT_REQUIRED` chưa chứng minh rằng R2 được tuân thủ. Hệ thống có thể đã chọn giám đốc, tạo công việc, sau đó mới phát hiện thiếu chứng từ và trả lại phiếu.

Với ca thiếu chứng từ, cần bằng chứng ở mức phù hợp để xác nhận bước chọn cấp chưa được thực hiện và chưa phát sinh công việc duyệt. Nếu đã tạo rồi hủy công việc, điều đó vẫn không chứng minh được yêu cầu “trả lại trước khi chọn cấp”.

Nhật ký minh họa cho ca 25.000.000 đồng, thiếu chứng từ:

```text
VALIDATE_AMOUNT -> VALID
CHECK_DOCUMENTS -> MISSING
RETURN_FOR_SUPPLEMENT
```

Một dấu vết vi phạm:

```text
VALIDATE_AMOUNT -> VALID
SELECT_LEVEL -> DIRECTOR
CREATE_APPROVAL_TASK
CHECK_DOCUMENTS -> MISSING
RETURN_FOR_SUPPLEMENT
```

Tên sự kiện trên là giả lập. Nhóm triển khai có thể cung cấp bằng chứng khác: kết quả quyết định trung gian, lời gọi được ghi nhận bởi bộ giả lập, nhật ký công việc hoặc truy vấn đối soát. Cần thống nhất cách quan sát trước khi nghiệm thu. Thứ tự đang được kiểm tra là thứ tự áp dụng quy tắc nghiệp vụ; không suy diễn từ đó rằng mọi thao tác tải dữ liệu của hạ tầng đều phải có cùng cấu trúc.

## 3. Chia miền đầu vào thành các nhóm có ý nghĩa

Phân hoạch tương đương giúp chọn các nhóm đầu vào có cùng lý do xử lý. Không nên chọn ngẫu nhiên nhiều số lớn nhỏ rồi coi số lượng ca là bằng chứng bao phủ.

### 3.1. Phân hoạch số tiền

Trong miền giá trị số đã chuẩn hóa theo đồng, có các nhóm chính:

| Nhóm | Ví dụ | Kỳ vọng theo quy tắc |
|---|---:|---|
| Số nguyên dương dưới ngưỡng | 1; 8.000.000; 19.999.999 | Nếu đủ chứng từ thì chọn trưởng bộ phận |
| Số nguyên dương từ ngưỡng | 20.000.000; 25.000.000 | Nếu đủ chứng từ thì chọn giám đốc |
| Bằng 0 | 0 | Không hợp lệ |
| Số nguyên âm | -1 | Không hợp lệ |
| Số dương có phần lẻ | 0,5; 19.999.999,5; 20.000.000,5 | Không hợp lệ vì không phải số nguyên |
| Số âm có phần lẻ | -0,5 | Không hợp lệ |

“Dương” và “nguyên” là hai điều kiện riêng. Kiểm tra `amount > 0` sẽ bỏ sót phần lẻ; kiểm tra tính nguyên mà bỏ điều kiện dương sẽ chấp nhận 0 và số âm.

Giá trị số rất lớn có thể cần kiểm thử giới hạn biểu diễn của giao diện hoặc bộ máy xử lý. Tuy nhiên, chưa có giới hạn nghiệp vụ tối đa nên không được tự viết rằng “trên X đồng phải từ chối”. Nếu nền tảng không biểu diễn chính xác được một giá trị thuộc miền nghiệp vụ, đó là vấn đề cần xử lý ở hợp đồng dữ liệu và kỹ thuật.

### 3.2. Phân hoạch tình trạng chứng từ

Với số tiền hợp lệ, hai nhóm đã có đáp án nghiệp vụ là:

- Đủ chứng từ: tiếp tục chọn cấp theo số tiền.
- Thiếu chứng từ: trả lại để bổ sung, chưa chọn cấp.

Trạng thái rỗng, chưa kiểm tra, không nhận được phản hồi hoặc mã trạng thái lạ không tự động đồng nghĩa với “thiếu”. Bộ kiểm thử cần liệt kê chúng như các đầu vào chưa có đầy đủ hợp đồng xử lý, rồi bổ sung đáp án được phê duyệt trước khi dùng làm tiêu chí nghiệm thu.

Không cần biết danh sách chứng từ thực tế để kiểm thử bảng quyết định trong bài. Có thể dùng trạng thái đủ/thiếu đã được bộ giả lập cung cấp. Kiểm thử việc xác định một bộ hồ sơ có thực sự đủ hay không là phạm vi khác và cần danh sách chứng từ đã xác nhận.

### 3.3. Phân hoạch biểu diễn dữ liệu

Trong tích hợp, cùng một ý định có thể đến dưới các dạng:

```text
20000000
"20000000"
"20.000.000"
null
thiếu trường amountVnd
true
```

Không nên tự coi tất cả là dữ liệu số tương đương. Chuỗi có dấu chấm có thể là định dạng hiển thị; `null` khác với số 0; giá trị boolean không phải số tiền chỉ vì một ngôn ngữ lập trình cho phép chuyển kiểu.

**Giả định giao diện bổ sung cho ví dụ:** hàm quyết định nhận `amountVnd` là giá trị số đã chuẩn hóa và `documentState` thuộc tập `COMPLETE`, `MISSING`. Việc nhận chuỗi, chuẩn hóa dấu phân cách hoặc báo lỗi khi thiếu trường nằm ở hợp đồng giao diện riêng. Nếu chọn giao diện nghiêm ngặt chỉ nhận số, phải kiểm thử việc từ chối chuỗi tại đúng lớp đó, không mô tả lựa chọn kỹ thuật này như một quy tắc tiền tệ đã được cung cấp.

Kiểm thử ít nhất hai điểm: dữ liệu thô được chuyển đổi đúng theo hợp đồng; giá trị đã chuyển đổi được đưa đúng vào quyết định. Một bảng quyết định đúng vẫn có thể nhận 20 thay vì 20.000.000 do lỗi đơn vị ở lớp tích hợp.

## 4. Chọn giá trị biên theo miền hợp lệ

Có hai ranh giới chính: điều kiện số nguyên dương và ngưỡng phân cấp 20.000.000 đồng.

### 4.1. Ranh giới tại 0

Trong miền số nguyên, bộ ba sát biên là:

```text
-1, 0, 1
```

Kết quả mong đợi:

- `-1`: không hợp lệ.
- `0`: không hợp lệ.
- `1`: hợp lệ về số tiền; tiếp tục kiểm tra chứng từ.

Bổ sung `0,5` để kiểm tra riêng điều kiện nguyên. Không được dùng `0,5` thay cho `1` như “giá trị hợp lệ ngay trên 0”, vì miền số tiền hợp lệ của bài là số nguyên dương.

### 4.2. Ranh giới tại 20 triệu đồng

Với phiếu đủ chứng từ:

| Giá trị | Kỳ vọng |
|---:|---|
| 19.999.999 đồng | Trưởng bộ phận |
| 20.000.000 đồng | Giám đốc |
| 20.000.001 đồng | Giám đốc |

Đơn vị nhỏ nhất trong miền số nguyên theo đồng là 1 đồng. Vì vậy, các giá trị sát ngưỡng trên có khoảng cách 1, không phải một tỷ lệ tùy chọn như 10%.

Các giá trị `19.999.999,5` và `20.000.000,5` là ca kiểm tra tính nguyên. Chúng phải dừng ở R1, không được phân vào nhánh trưởng bộ phận hoặc giám đốc chỉ dựa trên phép so sánh với ngưỡng.

Nếu dùng JSON cho dữ liệu tự động, số phần lẻ được viết bằng dấu chấm, ví dụ `20000000.5`. Dấu phẩy trong diễn giải tiếng Việt chỉ là cách trình bày. Không đưa dấu phân tách hàng nghìn vào một giá trị số JSON.

### 4.3. Không kiểm tra biên trong một chiều duy nhất

Các ca 19.999.999 và 20.000.000 đồng, đủ chứng từ, giúp kiểm tra ngưỡng. Các ca có cùng số tiền nhưng thiếu chứng từ giúp kiểm tra rằng ngưỡng không được xét trước điều kiện hồ sơ.

Bộ kiểm thử cần kết hợp điều kiện khi sự kết hợp có thể làm lộ lỗi ưu tiên. Không nhất thiết lấy toàn bộ tích Descartes của mọi giá trị, nhưng phải nêu được lý do bỏ hoặc giữ từng nhóm.

## 5. Lập bảng ca kiểm thử có thể truy vết

Dưới đây là bộ ca nền cho các quy tắc đã xác định. Cột “không được xảy ra” là một phần của đáp án, không phải ghi chú tùy chọn.

| ID | Số tiền, đồng | Chứng từ | Kết quả | Cấp duyệt | Không được xảy ra |
|---|---:|---|---|---|---|
| T01 | 1 | Đủ | `ROUTED` | `HEAD` | Bỏ qua phiếu vì số tiền nhỏ |
| T02 | 19.999.999 | Đủ | `ROUTED` | `HEAD` | Chọn giám đốc |
| T03 | 20.000.000 | Đủ | `ROUTED` | `DIRECTOR` | Chọn trưởng bộ phận |
| T04 | 20.000.001 | Đủ | `ROUTED` | `DIRECTOR` | Bỏ trống cấp hoặc chọn trưởng bộ phận |
| T05 | 19.999.999 | Thiếu | `SUPPLEMENT_REQUIRED` | `null` | Chọn trưởng bộ phận trước khi trả lại |
| T06 | 20.000.000 | Thiếu | `SUPPLEMENT_REQUIRED` | `null` | Chọn giám đốc trước khi trả lại |
| T07 | 25.000.000 | Thiếu | `SUPPLEMENT_REQUIRED` | `null` | Tạo công việc duyệt rồi mới trả lại |
| T08 | 0 | Đủ | `INVALID_AMOUNT` | `null` | Đi tiếp vào quyết định cấp duyệt |
| T09 | -1 | Thiếu | `INVALID_AMOUNT` | `null` | Dùng kết quả thiếu chứng từ thay cho lỗi số tiền |
| T10 | 19.999.999,5 | Đủ | `INVALID_AMOUNT` | `null` | Làm tròn hoặc chọn trưởng bộ phận |
| T11 | 20.000.000,5 | Đủ | `INVALID_AMOUNT` | `null` | Cắt phần lẻ hoặc chọn giám đốc |
| T12 | 1 | Thiếu | `SUPPLEMENT_REQUIRED` | `null` | Chọn cấp vì số tiền nhỏ |
| T13 | 0,5 | Thiếu | `INVALID_AMOUNT` | `null` | Trả lại bổ sung trước khi xử lý lỗi số tiền |

T09 và T13 kiểm tra ưu tiên khi có đồng thời nhiều vấn đề. Không chỉ kiểm tra từng điều kiện trong tình huống các điều kiện còn lại đều hợp lệ.

T02 và T03 phân biệt hai phía của ngưỡng. T03 và T06 có cùng số tiền nhưng khác trạng thái chứng từ, giúp phát hiện mô hình chọn giám đốc chỉ vì đạt ngưỡng. T10 và T11 phát hiện việc âm thầm chuẩn hóa phần lẻ chưa được cho phép.

### Một mẫu đặc tả ca chi tiết

```text
ID: T06
Quy tắc liên quan: R1, R2; không được thực thi chọn cấp R4.
Mục đích: kiểm tra thiếu chứng từ tại đúng ngưỡng 20 triệu đồng.

Dữ liệu:
  amountVnd = 20000000
  documentState = MISSING

Tiền điều kiện của môi trường kiểm thử:
  - Dữ liệu đã dùng đơn vị đồng.
  - Chứng từ được bộ giả lập xác định là MISSING.
  - Không có công việc duyệt tồn tại từ một lần chạy khác.

Thao tác:
  Đánh giá phiếu một lần trong môi trường kiểm thử.

Kết quả mong đợi:
  code = SUPPLEMENT_REQUIRED
  assignedLevel = null

Bằng chứng cần thu:
  - Kiểm tra số tiền đạt điều kiện.
  - Kiểm tra chứng từ dẫn đến trả lại bổ sung.
  - Không có bước chọn cấp và không tạo công việc duyệt.

Ghi nhận khi thực thi:
  phiên bản quy tắc, phiên bản mô hình, dữ liệu đầu vào,
  kết quả thô, dấu vết liên quan và trạng thái ca.
```

Tiền điều kiện về công việc tồn tại nhằm tránh đọc nhầm dữ liệu cũ của bài kiểm thử; nó không tự đặt chính sách nghiệp vụ cho việc nộp lại phiếu. Khi kiểm thử nộp lại hoặc chạy lại, cần một bộ ca riêng với quy tắc vòng đời đã được làm rõ.

## 6. Kiểm tra mức bao phủ bằng nghĩa vụ cụ thể

Một báo cáo “100% ca đã chạy” chỉ nói rằng nhóm đã thực hiện danh sách hiện có. Nó không chứng minh danh sách đó bao phủ đầy đủ quy tắc.

Có thể xây ma trận nghĩa vụ kiểm thử:

| Nghĩa vụ | Ca tiêu biểu | Bằng chứng cần có |
|---|---|---|
| Loại số tiền bằng 0 và âm | T08, T09 | Kết quả không hợp lệ, chưa chọn cấp |
| Loại số dương có phần lẻ | T10, T11, T13 | Không làm tròn hoặc bỏ phần lẻ |
| Chấp nhận số nguyên dương nhỏ nhất | T01, T12 | Tiếp tục đến kiểm tra chứng từ |
| Trả lại trước khi chọn cấp | T05, T06, T07 | Kết quả và dấu vết không có chọn cấp |
| Chọn trưởng bộ phận dưới ngưỡng | T01, T02 | Đúng cấp cho phiếu đủ chứng từ |
| Chọn giám đốc tại và trên ngưỡng | T03, T04 | Đúng cấp, đặc biệt tại 20.000.000 |
| Ưu tiên số tiền khi có nhiều lỗi | T09, T13 | R1 được áp dụng trước bước chứng từ |

Không cộng số dòng trong bảng thành một tỷ lệ bao phủ chung nếu các nghĩa vụ chưa được định nghĩa rõ và thống nhất trọng số. Nhóm có thể báo riêng bao phủ quy tắc, giá trị biên, tổ hợp ưu tiên và lỗi tích hợp.

Ví dụ, chạy một ca lỗi số tiền, một ca thiếu chứng từ và một ca cho mỗi cấp có thể cho thấy cả bốn quy tắc đã được chạm tới. Tuy nhiên, nếu không có số tiền đúng bằng 20.000.000 hoặc số dương có phần lẻ, lỗi ở dấu so sánh hoặc điều kiện nguyên vẫn chưa được kiểm tra.

Mỗi khi quy tắc thay đổi, cần biết ca nào phải cập nhật và ca nào phải giữ để phát hiện ảnh hưởng ngoài ý muốn. Không thay toàn bộ đáp án theo kết quả mới của chương trình trước khi xác nhận nội dung thay đổi đã được phê duyệt.

## 7. Dùng các lỗi giả định để đánh giá sức phát hiện của bộ ca

Một cách rà soát thiết kế kiểm thử là đặt câu hỏi: nếu triển khai sai theo một cách cụ thể, ca nào sẽ phát hiện? Những lỗi dưới đây là giả định học tập, không phải kết quả đã quan sát ở một hệ thống thực tế.

| Lỗi giả định | Ca phân biệt được | Dấu hiệu thất bại |
|---|---|---|
| Chỉ chọn giám đốc khi số tiền lớn hơn 20 triệu | T03 | 20 triệu bị chuyển cho trưởng bộ phận hoặc không có cấp |
| Chọn trưởng bộ phận khi số tiền nhỏ hơn hoặc bằng 20 triệu | T03 | Giá trị đúng ngưỡng vào sai nhánh |
| Chỉ kiểm tra số tiền dương, không kiểm tra tính nguyên | T10, T11, T13 | Chấp nhận số tiền có phần lẻ |
| Kiểm tra chứng từ trước khi kiểm tra số tiền | T09, T13 | Trả lại bổ sung thay vì dừng ở lỗi số tiền |
| Chọn cấp trước rồi mới kiểm tra chứng từ | T05, T06, T07 | Có dấu vết chọn cấp hoặc công việc duyệt |
| Mặc định chọn trưởng bộ phận khi không tính được kết quả | Ca lỗi kỹ thuật được đặc tả riêng | Lỗi trở thành một quyết định nghiệp vụ có vẻ thành công |
| Đổi đơn vị 20 triệu thành 20 ở bộ chuyển đổi | Ca tích hợp với dữ liệu thô và dữ liệu sau chuyển đổi | Giá trị đi vào quyết định khác giá trị phiếu |

Cách làm này giúp phát hiện bộ ca quá yếu, chẳng hạn mọi ví dụ đều ở xa ngưỡng. Không cần sửa mã sản phẩm thật để tạo lỗi nếu việc đó không phù hợp; có thể dùng bảng giả định hoặc bản sao mô hình trong môi trường kiểm thử.

Nếu mô hình DMN có quy định về số lượng kết quả được trả về hoặc cách xử lý nhiều quy tắc cùng khớp, cần kiểm tra hợp đồng đó trên phiên bản mô hình và engine đang dùng. Không suy ra rằng một hình vẽ hoặc một tên hit policy tự bảo đảm mọi tình huống đều có kết quả duy nhất và đầy đủ. Với bài này, nghĩa vụ nghiệp vụ là phiếu hợp lệ, đủ chứng từ nhận đúng một cấp theo ngưỡng đã xác nhận.

## 8. Thiết kế tình huống ngoại lệ mà không bịa chính sách

Ngoại lệ không phải một nhóm đồng nhất. Phân biệt ít nhất ba loại:

| Loại | Ví dụ | Cách xây đáp án |
|---|---|---|
| Trường hợp nghiệp vụ đã có quy tắc | Số tiền bằng 0; phiếu thiếu chứng từ | Dùng trực tiếp R1, R2 |
| Trường hợp nghiệp vụ chưa được xác định | Chưa xác minh được hồ sơ; đề nghị xử lý đặc biệt | Ghi điểm cần làm rõ, chưa kết luận kết quả cụ thể |
| Sự cố kỹ thuật hoặc tích hợp | Không gọi được dịch vụ chứng từ; mô hình không tải được | Dùng hợp đồng xử lý lỗi đã thống nhất; kiểm tra không tạo kết quả thành công giả |

Có thể đề xuất cơ chế tạm dừng, báo lỗi có thể thử lại hoặc chuyển xử lý thủ công cho sự cố kỹ thuật. Những phương án này cần quyết định và đặc tả; bài học không coi chúng là quyền hạn hay quy trình đã tồn tại.

Tương tự, nếu phản hồi quá chậm, bộ kiểm thử phải dựa trên thời hạn kỹ thuật hoặc SLA đã được cung cấp. Chưa có thời hạn thì chỉ đo và báo số liệu; không tự gắn nhãn “vi phạm SLA sau 30 phút”.

### Những câu hỏi phải làm rõ trước khi chốt ca ngoại lệ

- Trạng thái chưa xác minh chứng từ được biểu diễn thế nào, khác với thiếu chứng từ ra sao?
- Khi nhận lại cùng yêu cầu, hệ thống nhận diện một lần xử lý bằng khóa nào?
- Quy tắc nào áp dụng cho phiếu đã chọn cấp rồi được sửa số tiền hoặc bổ sung chứng từ?
- Nếu thay phiên bản quyết định trong lúc phiếu đang chờ, phiên bản nào chi phối lần đánh giá tiếp theo?
- Lỗi ở lớp chuyển đổi dữ liệu được trả về theo hợp đồng nào và có thể phát sinh tác động gì trước lỗi?

Đây là các câu hỏi phân tích yêu cầu, không phải chỗ để người viết kiểm thử tự đặt ra chính sách. Có thể ghi trạng thái ca là `BLOCKED_ORACLE` trong hệ thống quản lý kiểm thử giả lập khi chưa có đáp án đã xác nhận; không tính ca đó là đã đạt.

## 9. Hai ví dụ độc lập về ngoại lệ do gửi lại và sai thứ tự

Các ví dụ sau độc lập với bài duyệt phiếu. Chúng minh họa cách thiết kế kiểm thử ngoại lệ, không bổ sung quy tắc hoàn tiền hay giao hàng vào bảng cấp duyệt.

### 9.1. Hoàn tiền: phân biệt yêu cầu nghiệp vụ với lần truyền

Dữ kiện: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai được gửi trùng.

**Giả định phục vụ kiểm thử:** hai yêu cầu hợp lệ được nhận diện bằng `RF01`, `RF02`; lần gửi trùng giữ nguyên khóa `RF02`. Không có phí hay giao dịch khác trong phạm vi đối soát này.

| Lần nhận | Khóa yêu cầu | Số tiền, đồng | Ý nghĩa đối với phép đối soát |
|---|---|---:|---|
| 1 | RF01 | 300.000 | Yêu cầu hoàn thứ nhất |
| 2 | RF02 | 200.000 | Yêu cầu hoàn thứ hai |
| 3 | RF02 | 200.000 | Bản gửi lại của yêu cầu thứ hai |

Nếu hai yêu cầu thực tế đã được thực hiện thành công đúng một lần mỗi yêu cầu, tổng hoàn là 500.000 đồng, phần giá trị đơn hàng còn lại sau hai lần hoàn là 400.000 đồng. Không cộng lần truyền thứ ba thành một lần hoàn mới để ra 700.000 đồng.

Ca kiểm thử cần kiểm tra cả phản hồi cho lần gửi lại và bằng chứng không tạo thêm bút toán hoàn. Tổng số tiền đúng chưa đủ nếu hệ thống có nhiều bút toán sai rồi bù trừ. Không dùng riêng số tiền 200.000 làm khóa chống trùng: hai yêu cầu độc lập có thể có cùng số tiền.

Việc dùng khóa nào, phạm vi duy nhất của khóa và cách xử lý cùng khóa nhưng khác nội dung phải được hợp đồng thực tế xác định. Các mã RF01/RF02 là giả định minh họa, không phải khóa đã được cung cấp sẵn.

### 9.2. API giao hàng: phân biệt thứ tự nhận với thứ tự nghiệp vụ

Dữ kiện: sự kiện API giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Đối soát theo mã vận đơn và mã sự kiện.

Bộ ca nên có:

1. Hai sự kiện của cùng vận đơn đến ngược thứ tự nghiệp vụ.
2. Cùng cặp mã vận đơn + mã sự kiện xuất hiện nhiều lần.
3. Có dấu hiệu thiếu sự kiện cần đối soát với nguồn được xác định.
4. Hai vận đơn khác nhau có mã sự kiện giống nhau để kiểm tra phạm vi khóa.

Đáp án phải dựa trên hợp đồng về thời điểm sự kiện, thứ tự hoặc quy tắc chuyển trạng thái thực tế. Không mặc định rằng bản nhận sau cùng luôn là trạng thái nghiệp vụ mới nhất. Không có sự kiện cũng chưa đủ để kết luận hoạt động chưa xảy ra; có thể là sự kiện đã thất lạc.

Bằng chứng cần phân biệt dữ liệu nhận thô, kết quả nhận diện trùng, trạng thái sau xử lý và kết quả đối soát. Không tự thêm tên trạng thái giao hàng, thời hạn chờ sự kiện hoặc chính sách bồi thường khi các quy tắc đó chưa được cung cấp.

## 10. Tổ chức kiểm thử ở các lớp phù hợp

Một ca bảng quyết định có thể đúng trong công cụ mô hình nhưng sai khi đi qua ứng dụng do ánh xạ dữ liệu, phiên bản hoặc tác động ngoài dự kiến.

| Lớp kiểm thử | Câu hỏi chính | Ví dụ bằng chứng |
|---|---|---|
| Quyết định độc lập | Với đầu vào đã chuẩn hóa, quy tắc trả đúng kết quả không? | Input/output, quy tắc khớp, phiên bản mô hình |
| Tích hợp | Dữ liệu được chuyển đúng đơn vị, trường và trạng thái không? | Payload thô, dữ liệu sau ánh xạ, lời gọi đến mô hình |
| Quy trình | Trả lại, chọn cấp và tạo công việc có đúng thứ tự không? | Dấu vết xử lý và đối soát công việc |
| Báo cáo vận hành | Thời gian chờ và tỷ lệ sai cấp có được tính đúng không? | Dữ liệu sự kiện, tập mẫu số, công thức, mốc chốt |

Dùng bộ giả lập hoặc môi trường phù hợp để kiểm thử tác động. Không chạy lặp các ca hoàn tiền, tạo công việc hay thông báo trên hệ thống thật chỉ để thu thêm kết quả so sánh.

Mã giả dưới đây minh họa cấu trúc kiểm tra, không phải một chương trình đã chạy hoặc một triển khai engine cụ thể:

```text
for each case in confirmed_cases:
    reset_test_fixture(case)
    result, trace = evaluate_in_test_environment(case.input)

    assert result.code == case.expected.code
    assert result.assignedLevel == case.expected.assignedLevel

    if case.expected.code == INVALID_AMOUNT:
        assert trace.business_validation_starts_with_amount
        assert trace.has_no_level_selection
        assert approval_tasks_created == 0

    if case.expected.code == SUPPLEMENT_REQUIRED:
        assert trace.amount_validated_before_document_decision
        assert trace.has_no_level_selection
        assert approval_tasks_created == 0

    save_evidence(case.id, model_version, result, trace)
```

Phép đếm công việc phải giới hạn theo phiếu và lần chạy kiểm thử, tránh đếm nhầm công việc tồn tại từ ca khác. Với đầu vào cần làm rõ, không tự thêm vào `confirmed_cases` cùng một đáp án do người viết mã đoán ra.

## 11. Thực hành A: tìm lỗi bị che bởi kết quả cuối

### Đề bài

Dùng R1–R4 và hợp đồng kết quả giả lập của bài. Bảng dưới là **kết quả giả lập của một bản triển khai**, chưa phải kết quả đã thực thi trên một engine.

| Lượt | Số tiền, đồng | Chứng từ | Kết quả cuối được báo | Cấp trong kết quả cuối | Dấu vết liên quan |
|---|---:|---|---|---|---|
| P01 | 19.999.999 | Đủ | `ROUTED` | `HEAD` | Kiểm tra tiền, kiểm tra chứng từ, chọn cấp |
| P02 | 20.000.000 | Đủ | `ROUTED` | `HEAD` | Kiểm tra tiền, kiểm tra chứng từ, chọn cấp |
| P03 | 25.000.000 | Thiếu | `SUPPLEMENT_REQUIRED` | `null` | Kiểm tra tiền, chọn giám đốc, tạo công việc, phát hiện thiếu chứng từ, trả lại |
| P04 | 0 | Thiếu | `SUPPLEMENT_REQUIRED` | `null` | Kiểm tra chứng từ trước, trả lại ngay |
| P05 | 19.999.999,5 | Đủ | `ROUTED` | `HEAD` | Kiểm tra lớn hơn 0, kiểm tra chứng từ, chọn cấp |
| P06 | 1 | Đủ | `ROUTED` | `HEAD` | Kiểm tra tiền, kiểm tra chứng từ, chọn cấp |
| P07 | 25.000.000 | Đủ | `ROUTED` | `DIRECTOR` | Kiểm tra tiền, kiểm tra chứng từ, chọn cấp |
| P08 | 20.000.001 | Thiếu | `SUPPLEMENT_REQUIRED` | `null` | Kiểm tra tiền, kiểm tra chứng từ, trả lại; không chọn cấp, không tạo công việc |

Trong bài tập, mô tả “kiểm tra tiền” ở các lượt ngoài P05 có nghĩa đã kiểm tra cả tính nguyên và điều kiện dương. Ngoài dấu vết nêu trong bảng, không có bằng chứng về tác động khác. Các lượt độc lập, không dùng dữ liệu lượt trước để sửa đáp án lượt sau.

Hãy thực hiện:

1. Viết kết quả mong đợi cho từng lượt trước khi so sánh với kết quả được báo.
2. Phân loại đạt hoặc không đạt trong phạm vi bằng chứng được cho.
3. Nêu quy tắc bị vi phạm và bằng chứng tối thiểu để báo lỗi.
4. Chỉ ra lượt nào có thể bị đánh giá nhầm nếu chỉ kiểm tra phản hồi cuối.
5. Thêm một ca sát biên trên, một ca số âm đi cùng thiếu chứng từ và một ca số dương có phần lẻ trên ngưỡng.

### Tự đối chiếu

| Lượt | Kết luận theo dữ liệu bài tập | Lý do |
|---|---|---|
| P01 | Đạt | Đủ chứng từ, dưới ngưỡng, trưởng bộ phận |
| P02 | Không đạt | Đúng 20 triệu phải chọn giám đốc |
| P03 | Không đạt | Kết quả cuối có vẻ đúng nhưng đã chọn cấp và tạo công việc trước khi trả lại |
| P04 | Không đạt | 0 phải dừng ở kiểm tra số tiền, không trả kết quả thiếu chứng từ trước |
| P05 | Không đạt | Số tiền có phần lẻ không hợp lệ |
| P06 | Đạt | 1 là số nguyên dương, đủ chứng từ, thuộc nhánh trưởng bộ phận |
| P07 | Đạt | 25 triệu, đủ chứng từ, thuộc nhánh giám đốc |
| P08 | Đạt | Thiếu chứng từ được trả lại trước khi chọn cấp |

Có bốn lượt không đạt: P02, P03, P04, P05. Đây là số ca lỗi trong bộ dữ liệu học tập, không phải tỷ lệ sai cấp vận hành. Những lượt số tiền không hợp lệ hoặc thiếu chứng từ có cách xử lý riêng và không được tùy tiện đưa vào mẫu số của chỉ số sai cấp dành cho phiếu đủ điều kiện phân cấp.

Ba ca bổ sung có thể là:

- 20.000.001 đồng, đủ chứng từ: `ROUTED`, `DIRECTOR`.
- -1 đồng, thiếu chứng từ: `INVALID_AMOUNT`, không chọn cấp.
- 20.000.000,5 đồng, đủ chứng từ: `INVALID_AMOUNT`, không chọn cấp.

P03 cho thấy cần giữ bằng chứng trung gian. Việc xóa hoặc hủy công việc sai sau đó không khiến lần xử lý ban đầu trở thành tuân thủ R2.

## 12. Thực hành B: kiểm thử chính các chỉ số nghiệm thu

Một quyết định đúng nhưng chỉ số sai có thể làm báo cáo che khuất vấn đề vận hành. Thiết kế kiểm thử cần bao gồm cách chọn tập mẫu, mốc thời gian và cách xử lý dữ liệu chưa đủ.

### Đề bài và định nghĩa đo giả lập

Dùng bộ dữ liệu độc lập sau. Tất cả thời điểm cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt là 10:00. Không có SLA hoặc chỉ tiêu mục tiêu được cung cấp.

Trong bài tập:

- Tỷ lệ sai cấp được đo trên phiếu có số tiền nguyên dương, đủ chứng từ và đã quan sát được cấp được giao lần đầu.
- Một phiếu sai cấp nếu cấp được giao lần đầu khác cấp theo R3/R4. Sửa lại sau đó không xóa lỗi giao lần đầu.
- Thời gian chờ đã hoàn tất của lần giao đầu bằng thời điểm người nhận lần đầu bắt đầu xử lý trừ thời điểm giao lần đầu.
- Phiếu xác nhận chưa bắt đầu tại mốc chốt được báo tuổi chờ đang mở riêng.
- Thiếu bằng chứng về thời điểm bắt đầu không tự đồng nghĩa với chưa bắt đầu.

| Phiếu | Số tiền, đồng | Chứng từ/trạng thái | Cấp được giao lần đầu | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| L01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:05 |
| L02 | 20.000.000 | Đủ; sau đó đã sửa cấp | Trưởng bộ phận | 09:10 | 09:25 |
| L03 | 25.000.000 | Đủ | Giám đốc | 09:20 | 09:45 |
| L04 | 18.000.000 | Đủ; xác nhận chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:30 | Chưa bắt đầu |
| L05 | 19.000.000 | Đủ; nguồn bắt đầu chưa xác minh | Trưởng bộ phận | 09:35 | Chưa biết |
| L06 | 0 | Dừng do số tiền không hợp lệ | Không có | — | — |
| L07 | 25.000.000 | Thiếu; đã trả lại trước khi chọn cấp | Không có | — | — |

Cấp được giao lần đầu của L01–L05 có bằng chứng đầy đủ. Chưa có thời điểm bắt đầu ở cấp đúng sau khi sửa L02; cũng chưa có dữ liệu phê duyệt cuối cùng của các phiếu.

Hãy xác định:

1. Tử số, mẫu số và tỷ lệ sai cấp.
2. Các khoảng chờ đã hoàn tất và giá trị trung bình.
3. Tuổi chờ đang mở đã được xác nhận tại mốc chốt.
4. Cách trình bày L05 và các kết luận chưa thể đưa ra.
5. Những ca kiểm thử cần có để báo cáo không nhầm dữ liệu thiếu với số 0.

### Tự đối chiếu

Tập phiếu đủ điều kiện và đã quan sát cấp đầu là L01–L05: 5 phiếu. L02 phải do giám đốc duyệt nhưng được giao lần đầu cho trưởng bộ phận. Các cấp đầu còn lại trong tập phù hợp ngưỡng.

```text
Tỷ lệ sai cấp lần đầu = 1 / 5 × 100% = 20%.
```

L06 và L07 không thuộc mẫu số đã định nghĩa: một phiếu không hợp lệ về số tiền, một phiếu thiếu chứng từ và được trả lại trước khi phân cấp. Cần tiếp tục kiểm thử rằng các nhóm này không bị giao cấp; không vì loại khỏi chỉ số sai cấp mà bỏ qua hành vi sai nếu nó xảy ra.

Ba khoảng chờ đã hoàn tất của lần giao đầu:

```text
L01: 09:05 - 09:00 = 5 phút.
L02: 09:25 - 09:10 = 15 phút.
L03: 09:45 - 09:20 = 25 phút.

Trung bình của 3 khoảng chờ đã hoàn tất
= (5 + 15 + 25) / 3
= 15 phút.
```

Đây là trung bình của những lần chờ đã có điểm kết thúc theo định nghĩa, không phải trung bình của toàn bộ phiếu đã giao. Nó cũng không phải thời gian đến khi người có đúng thẩm quyền bắt đầu xử lý, vì chưa có mốc đó sau khi sửa cấp của L02.

L04 có tuổi chờ đang mở được xác nhận là `10:00 - 09:30 = 30 phút`. Báo riêng số này, không coi 10:00 là thời điểm người nhận đã bắt đầu xử lý.

L05 có trạng thái chờ chưa xác minh. Không gán thời gian chờ bằng 0; không khẳng định đang mở 25 phút chỉ từ việc thiếu bản ghi bắt đầu. Cần đối soát nguồn dữ liệu. Việc thiếu dữ liệu bắt đầu không làm L05 biến mất khỏi mẫu số sai cấp vì cấp đầu của nó đã được xác minh.

Không đủ căn cứ để tính thời gian đến phê duyệt cuối, thời gian chờ ở cấp đúng sau sửa hoặc tỷ lệ vi phạm SLA. Chưa có SLA và các mốc cần thiết.

Các ca kiểm thử báo cáo nên bao gồm:

- Bắt đầu đúng bằng thời điểm giao: khoảng chờ hoàn tất bằng 0 và có đủ hai mốc; khác với thiếu mốc bắt đầu.
- Chưa bắt đầu được xác nhận: giữ trạng thái mở, không ghi thời điểm kết thúc giả.
- Thiếu dữ liệu bắt đầu: giữ trạng thái chưa xác minh, không tự chuyển thành mở hoặc hoàn tất.
- Thời điểm bắt đầu sớm hơn thời điểm giao: báo dữ liệu bất thường để đối soát, không lấy trị tuyệt đối làm thời gian chờ.
- Nguồn thời gian khác múi giờ: chuẩn hóa theo hợp đồng trước khi trừ; không tự đoán múi giờ bị thiếu.
- Phiếu từng giao sai rồi sửa: chỉ số giao lần đầu vẫn ghi nhận lần sai.
- Nhóm không được phân cấp: theo dõi vi phạm riêng nếu xuất hiện công việc duyệt, không đưa lẫn vào mẫu số đủ điều kiện mà thiếu giải thích.

## 13. Giữ bộ kiểm thử cùng hồ sơ quản trị quyết định

Bộ kiểm thử có ích lâu dài khi người khác biết nó đang xác nhận phiên bản nào và dựa trên quy tắc nào. Một hồ sơ tối thiểu nên giữ:

| Thành phần | Nội dung cần truy lại |
|---|---|
| Cơ sở nghiệp vụ | R1–R4, người hoặc nguồn xác nhận trong dự án thực tế, điểm còn mở |
| Phiên bản quyết định | Mô hình, bảng quy tắc, ngày hiệu lực và cấu hình có liên quan |
| Bộ dữ liệu kiểm thử | Đơn vị, biểu diễn trường, trạng thái chứng từ, dữ liệu độc lập hay dùng chung |
| Kỳ vọng | Kết quả, cấp duyệt, thứ tự cần tuân thủ và tác động bị cấm |
| Bằng chứng thực thi | Dữ liệu vào, kết quả thô, dấu vết và đối soát theo mã ca |
| Kết luận | Đạt, không đạt, chưa chạy hoặc thiếu cơ sở phán định; lỗi và phạm vi ảnh hưởng |

Khi quy tắc thay đổi, cập nhật ca có chủ đích và lưu lý do đổi đáp án. Khi chỉ đổi cách triển khai, các kỳ vọng nghiệp vụ đã xác nhận vẫn là căn cứ để phát hiện sai lệch. Kết quả được trình bày trong bài là dữ liệu giả lập để học cách thiết kế; chúng không chứng minh một engine, mô hình hay ứng dụng cụ thể đã vượt qua kiểm thử.

Một bộ kiểm thử tốt phải phát hiện được cả chọn sai cấp tại ngưỡng, chấp nhận sai số tiền, áp dụng sai thứ tự và báo cáo sai chỉ số. Giá trị của BA nằm ở việc làm rõ những nghĩa vụ này trước khi kết quả được dùng để nghiệm thu hay đánh giá hiệu quả thay đổi.
