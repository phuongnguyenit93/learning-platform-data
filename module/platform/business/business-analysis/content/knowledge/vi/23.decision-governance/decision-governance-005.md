# Đối chiếu kết quả mô hình với kết quả được chuyên gia xác nhận

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- tạo một bộ ca có đầu vào, bối cảnh và kết quả mong đợi đủ rõ để chuyên gia xác nhận;
- phân biệt xác nhận nghiệp vụ với việc mô hình chạy được hoặc engine hỗ trợ đúng chuẩn;
- đối chiếu toàn bộ đầu ra và điều kiện hành động, không chỉ nhìn một nhãn cuối cùng;
- phân loại sai lệch giữa mô hình, dữ liệu, phiên bản và kết quả chuẩn;
- xử lý bất đồng của chuyên gia mà không sửa kết quả mong đợi chỉ để làm báo cáo xanh;
- lưu bằng chứng tái hiện và sử dụng bộ ca đã xác nhận cho các lần thay đổi tiếp theo.

Đối chiếu kết quả mô hình là một hoạt động quản trị: tổ chức cần biết logic đã được mô hình hóa có phản ánh đúng điều được người có chuyên môn và thẩm quyền xác nhận hay không. BA nối các quy tắc nguồn với một tập ca cụ thể, giải thích được tại sao mỗi kết quả là đúng và chỉ ra phần chưa đủ căn cứ.

Các tình huống, mã kết quả và báo cáo trong bài là giả lập hoặc đề xuất cho học tập. Bài không ghi nhận một lần chạy engine, một xác nhận của chuyên gia ngoài đời hoặc một quyết định nghiệm thu thực tế. Các bảng kết quả mong đợi được suy từ dữ kiện đề bài; khi áp dụng vào dự án thật, cần người có phạm vi phù hợp xác nhận trước khi dùng làm căn cứ chấp nhận.

## 2. Đang đối chiếu điều gì?

### 2.1. Ba câu hỏi khác nhau

| Câu hỏi | Bằng chứng cần có | Điều chưa thể suy ra |
|---|---|---|
| Mô hình có đánh giá được không? | chạy trên engine, không có lỗi ngăn đánh giá, đầu ra đúng cấu trúc | chưa chứng minh ý nghĩa nghiệp vụ đúng |
| Engine có thực hiện đúng cấu trúc DMN/FEEL đang dùng không? | kiểm tra ngữ nghĩa và hỗ trợ tính năng trên phiên bản engine | chưa chứng minh quy tắc nội bộ được chọn đúng |
| Kết quả mô hình có khớp điều chuyên gia xác nhận không? | ca đầu vào, kết quả mong đợi, nguồn và xác nhận nghiệp vụ, kết quả chạy có thể tái hiện | chưa chứng minh toàn bộ giá trị triển khai hoặc mọi trường hợp đều đúng |

DMN TCK là ví dụ về cách tách mô hình, dữ liệu đầu vào và kết quả mong đợi để đối chiếu hành vi triển khai DMN. Bộ này phục vụ kiểm tra tính tương thích với chuẩn; nó không thay thế bộ ca theo chính sách của một tổ chức. Xem [DMN TCK repository](https://github.com/dmn-tck/tck).

IIBA cũng phân biệt việc kiểm tra chất lượng, tính nhất quán và khả năng sử dụng của đặc tả với việc xác nhận sự phù hợp của yêu cầu đối với mục tiêu nghiệp vụ. Vì vậy, một mô hình đúng ký pháp chưa đủ cho kết luận về nghiệp vụ. Xem phần Verify Requirements và Validate Requirements trong [IIBA Business Analysis Core Standard](https://www.iiba.org/globalassets/standards-and-resources/core-standard/iiba-core-standard.pdf).

### 2.2. Kết quả chuẩn là căn cứ đối chiếu

Trong kiểm thử, nguồn dùng để xác định kết quả mong đợi thường được gọi là test oracle. Nguồn có thể là quy tắc đã có thẩm quyền, tính toán đã kiểm chứng hoặc tri thức chuyên môn đã được xác nhận. Khái niệm này được mô tả trong [ISTQB glossary — test oracle](https://istqb.vn/sites/default/files/istqb-download/istqb-glossary/glossary_version_3.01_-_terms_used_in_foundation_level.pdf).

Trong bài này, “kết quả chuẩn” là cách gọi ngắn cho kết quả mong đợi có đủ căn cứ và xác nhận đối với một ca, một phạm vi và một phiên bản quy tắc cụ thể. Nó không phải chân lý không thể sửa. Chuyên gia có thể hiểu sai dữ kiện, nguồn có thể thay đổi hoặc ca kiểm thử có thể thiếu bối cảnh.

### 2.3. Độc lập về căn cứ, không nhất thiết làm lại toàn bộ công việc

Nếu lấy đầu ra của mô hình rồi chép sang cột mong đợi, lần chạy lại chỉ chứng minh mô hình tái tạo hành vi trước đó. Nó có thể giữ nguyên một lỗi. Để xác nhận nghiệp vụ, cần kết quả mong đợi được suy ra từ nguồn và dữ kiện, thay vì từ chính logic đang được đánh giá.

Chuyên gia có thể đọc mô hình khi rà soát. Tuy vậy, nên yêu cầu họ giải thích kết luận bằng quy tắc nguồn và dữ kiện ca, không chỉ đồng ý vì bảng đã có một dòng như thế. Với ca khó hoặc có ảnh hưởng lớn, có thể nhờ người thứ hai giải độc lập trong phạm vi chuyên môn; đây là cơ chế đề xuất, không phải yêu cầu chung cho mọi ca.

## 3. Xác lập nguồn và người xác nhận

### 3.1. Chuyên gia xác nhận trong phạm vi nào?

Không phải chuyên gia nào cũng xác nhận được mọi đầu ra:

| Phạm vi | Người có thể phù hợp trong tình huống giả lập |
|---|---|
| Định nghĩa tiền và loại phiếu | chuyên gia nghiệp vụ tiếp nhận phiếu |
| Danh mục và trạng thái chứng từ | đầu mối quản lý chứng từ |
| Ngưỡng cấp duyệt | người hiểu nguồn quy tắc và được giao xác nhận cách áp dụng |
| Thứ tự, gửi trùng và thất lạc sự kiện | chuyên gia hợp đồng API và vận hành giao hàng |
| Dữ liệu và đơn vị tích hợp | đầu mối dữ liệu/hệ thống nguồn |
| Logic mô hình và đầu ra kỹ thuật | người rà soát DMN/FEEL và đội kiểm thử |

Người xác nhận tính đúng của một ca không tự có quyền thay đổi chính sách. Nếu ca chỉ có đáp án sau khi chọn một ngưỡng mới, cần xác định người có quyền với ngưỡng đó. Không đưa một ý kiến cá nhân chưa được giao quyền vào bộ chuẩn rồi coi là chính sách đã duyệt.

### 3.2. Các thành phần phải cùng phiên bản

Một kết quả chuẩn cần gắn với:

- quy tắc hoặc nguồn có hiệu lực;
- phạm vi ca: loại phiếu, đơn vị, kênh hoặc thời kỳ áp dụng;
- dữ liệu đầu vào và các giả định tiền đề;
- cấu trúc đầu ra và cách hiểu từng trường;
- người xác nhận, phạm vi xác nhận, thời điểm và bằng chứng;
- phiên bản bộ ca và lịch sử sửa kết quả mong đợi.

Một email “đồng ý” không có bản đính kèm hoặc mã phiên bản rõ ràng có thể không đủ để biết người gửi đã đồng ý ca nào. Cần chọn cách lưu phù hợp với công cụ tổ chức dùng, nhưng bảo đảm truy xuất được đúng nội dung đã xác nhận.

### 3.3. Khi chưa có một đáp án được xác nhận

Ghi ca là `CHUA_CHOT_CHUAN` hoặc mã tương đương đã thống nhất. Ca vẫn có giá trị vì làm lộ lỗ hổng yêu cầu, nhưng chưa được tính là ca có chuẩn đã đạt hoặc không đạt.

Ví dụ: số tiền hợp lệ nhưng trạng thái chứng từ là `UNKNOWN`. Dữ kiện gốc chỉ nói cách xử lý phiếu thiếu và đủ chứng từ. Bài đề xuất “cần xác minh, chưa chọn cấp” cho trạng thái chưa biết. Trong dự án thật, đề xuất này phải được xác nhận; không âm thầm gán `UNKNOWN` thành `FULL` hoặc coi đó là quy tắc sẵn có.

## 4. Xác định phạm vi đối chiếu và hợp đồng đầu ra

### 4.1. Tình huống chính

Dữ kiện giả lập bắt buộc:

1. Kiểm tra số tiền là số nguyên dương, đơn vị đồng trước tiên.
2. Nếu hợp lệ nhưng phiếu thiếu chứng từ, trả lại bổ sung trước khi chọn cấp duyệt.
3. Nếu hợp lệ và đủ chứng từ: dưới `20000000` đồng thuộc trưởng bộ phận; từ `20000000` đồng thuộc giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Quyết định đang xét là “kết quả tiếp nhận và cấp được chọn cho một phiếu”. Nó chưa quyết định người cụ thể ký, việc phê duyệt cuối cùng, thanh toán hoặc ủy quyền.

### 4.2. Mã kết quả đề xuất

| `code` | Ý nghĩa | `nextAction` | `targetLevel` |
|---|---|---|---|
| `INVALID_AMOUNT` | thiếu hoặc không thỏa số nguyên dương | `FIX_AMOUNT` | `null` |
| `DOCS_MISSING` | tiền hợp lệ, đã xác định thiếu chứng từ | `RETURN_FOR_DOCS` | `null` |
| `DOCS_UNKNOWN` | tiền hợp lệ, chưa có trạng thái chứng từ đáng tin | `VERIFY_DOCS` | `null` |
| `ROUTABLE` | tiền hợp lệ, chứng từ đủ | `ROUTE` | `DEPARTMENT_HEAD` hoặc `DIRECTOR` |

Các mã là thiết kế đề xuất để đối chiếu, không phải tên trường bắt buộc của DMN. Trong bài, `FULL` nghĩa chứng từ đã được xác minh đủ, `MISSING` nghĩa đã xác định thiếu. Có tệp tải lên chưa tự chứng minh `FULL`.

Đề xuất cho dữ liệu thiếu: tiền `null`, sai kiểu hoặc chưa có được đưa vào `INVALID_AMOUNT`, giữ lý do chi tiết ở trường phụ nếu cần. Chứng từ `null`, `UNKNOWN` hoặc mã ngoài danh mục được đưa vào `DOCS_UNKNOWN`, chưa chọn cấp. Những cách xử lý bổ sung này cần được chuyên gia xác nhận trong dự án thật.

### 4.3. Đầu ra tương đương phải đủ trường có ý nghĩa

Ví dụ kết quả mong đợi của phiếu thiếu chứng từ:

```json
{
  "code": "DOCS_MISSING",
  "nextAction": "RETURN_FOR_DOCS",
  "targetLevel": null
}
```

Nếu mô hình trả cùng `code` nhưng vẫn có `targetLevel: "DEPARTMENT_HEAD"`, ca không đạt. Hệ thống phía sau có thể dùng trường cấp để định tuyến dù giao diện hiển thị thông báo bổ sung.

Nếu mô hình chỉ trả `targetLevel: null` mà không có `code`, cũng chưa đủ để phân biệt sai tiền, thiếu chứng từ, cần xác minh hoặc lỗi đánh giá. Hợp đồng đầu ra phải xác định trường bắt buộc và ý nghĩa giá trị rỗng.

### 4.4. Tách kết quả kỹ thuật khỏi kết quả nghiệp vụ

Gói ghi nhận một lần chạy đề xuất:

```text
executionStatus: SUCCEEDED / FAILED
technicalDiagnostics: ...
modelVersion: ...
caseId: ...
businessResult:
  code: ...
  nextAction: ...
  targetLevel: ...
```

`INVALID_AMOUNT` có thể là kết quả nghiệp vụ hợp lệ của một lần đánh giá thành công. Ngược lại, engine lỗi không tải được mô hình không phải một phiếu sai tiền. Cả `businessResult` bằng `null` do lỗi kỹ thuật cũng không giống `targetLevel: null` có chủ ý bên trong một kết quả có mã đầy đủ.

## 5. Xây dựng bộ ca để chuyên gia xác nhận

### 5.1. Chọn theo nhóm quy tắc và điểm phân biệt

Không chỉ lấy các phiếu phổ biến. Bộ ca cần làm lộ sự khác biệt giữa các cách diễn đạt có thể sai:

- `19999999`, `20000000`, `20000001` để phân biệt `<`, `<=`, `>` và `>=`;
- tiền sai nhưng chứng từ đủ để phát hiện mô hình bỏ qua kiểm tra tiền;
- tiền sai và chứng từ thiếu để kiểm tra thứ tự ưu tiên;
- tiền hợp lệ, thiếu chứng từ ở cả hai phía ngưỡng để phát hiện chọn cấp trước;
- số lẻ, `0`, số âm và giá trị vắng để phát hiện làm tròn hoặc gán mặc định;
- trạng thái chứng từ chưa biết để phát hiện nhánh mặc định cho phép đi tiếp.

Đây là lựa chọn ca dựa trên quy tắc và rủi ro hiểu sai. Một số lượng ca lớn nhưng lặp cùng một nhánh không thay thế các ca phân biệt này.

### 5.2. Bảng đầu vào và kết quả mong đợi

Trong bảng, `H` viết tắt `DEPARTMENT_HEAD`, `D` là `DIRECTOR`; dấu `null` là giá trị rỗng có chủ ý của trường cấp. Kết quả chuẩn đề xuất dựa trên hợp đồng mục 4; phần xử lý dữ liệu thiếu/sai kiểu cần xác nhận khi áp dụng thật.

| Ca | `amount` | `docsStatus` | `code` | `nextAction` | `targetLevel` |
|---|---|---|---|---|---|
| C01 | `0` | `FULL` | `INVALID_AMOUNT` | `FIX_AMOUNT` | `null` |
| C02 | `-100` | `MISSING` | `INVALID_AMOUNT` | `FIX_AMOUNT` | `null` |
| C03 | `12500000.50` | `FULL` | `INVALID_AMOUNT` | `FIX_AMOUNT` | `null` |
| C04 | `null` | `FULL` | `INVALID_AMOUNT` | `FIX_AMOUNT` | `null` |
| C05 | `"20000000"` — chuỗi | `FULL` | `INVALID_AMOUNT` | `FIX_AMOUNT` | `null` |
| C06 | `12000000` | `MISSING` | `DOCS_MISSING` | `RETURN_FOR_DOCS` | `null` |
| C07 | `20000000` | `MISSING` | `DOCS_MISSING` | `RETURN_FOR_DOCS` | `null` |
| C08 | `12000000` | `UNKNOWN` | `DOCS_UNKNOWN` | `VERIFY_DOCS` | `null` |
| C09 | `19999999` | `FULL` | `ROUTABLE` | `ROUTE` | `H` |
| C10 | `20000000` | `FULL` | `ROUTABLE` | `ROUTE` | `D` |
| C11 | `20000001` | `FULL` | `ROUTABLE` | `ROUTE` | `D` |
| C12 | `1` | `FULL` | `ROUTABLE` | `ROUTE` | `H` |
| C13 | `0` | `MISSING` | `INVALID_AMOUNT` | `FIX_AMOUNT` | `null` |
| C14 | `25000000` | `null` | `DOCS_UNKNOWN` | `VERIFY_DOCS` | `null` |
| C15 | `50000000` | `FULL` | `ROUTABLE` | `ROUTE` | `D` |

C02 và C13 cần ưu tiên kết quả tiền, vì kiểm tra tiền đi trước. Điều này không có nghĩa phiếu thực sự đủ chứng từ; nó chỉ xác định kết quả xử lý hiện tại theo thứ tự đã cho. Nếu ứng dụng có thêm danh sách mọi lỗi, cần đặc tả danh sách đó riêng và bảo đảm không tạo cấp duyệt.

C05 dùng hợp đồng chỉ nhận số. Không viết ca như `20000000` rồi khi chạy lại gửi chuỗi; đó là hai đầu vào khác nhau. Nếu dự án cho phép chuyển chuỗi số, phải có bộ ca riêng cho lớp chuyển đổi và chuẩn hóa.

### 5.3. Ghi lý do, không chỉ ghi đáp án

Ví dụ phiếu đúng ngưỡng:

```text
caseId: C10
Nguồn: quy tắc giả lập "giám đốc duyệt từ 20 triệu đồng"
Tiền đề: số tiền 20000000 là số nguyên dương theo đồng; chứng từ FULL đã xác minh
Kết quả mong đợi:
  code = ROUTABLE
  nextAction = ROUTE
  targetLevel = DIRECTOR
Lý do: "từ" bao gồm đúng 20000000
Phạm vi xác nhận cần có: cách hiểu ngưỡng và điều kiện gọi
Trạng thái trong bài: kết quả minh họa, chưa phải xác nhận thực tế của một chuyên gia
```

Lý do giúp phát hiện trường hợp người xác nhận chỉ nhìn nhãn cấp mà chưa xét tiền đề. Nó cũng giúp người khác hiểu vì sao ca phải đổi hoặc không đổi khi quy tắc được sửa.

### 5.4. Phiên xác nhận của chuyên gia

Cách làm đề xuất:

1. Gửi đầu vào, nguồn và câu hỏi cần xác nhận; tránh chỉ gửi ảnh chụp đầu ra mô hình.
2. Yêu cầu chuyên gia xác định kết quả, lý do và điểm chưa rõ trong đúng phạm vi của họ.
3. So sánh ý kiến giữa các phạm vi có liên quan; ghi bất đồng thành vấn đề riêng.
4. Chốt kết quả mong đợi và cấu trúc so sánh sau khi có đủ căn cứ.
5. Lưu người xác nhận, phạm vi, thời điểm và phiên bản bộ ca.
6. Giữ trạng thái chưa chốt với ca chưa có đáp án được xác nhận; không ép chọn một giá trị để đủ tỷ lệ.

Người soạn có thể đề xuất đáp án để giảm thời gian chuẩn bị, nhưng chuyên gia cần có nguồn và khả năng phản biện độc lập. Việc tham dự một buổi họp không tự đồng nghĩa đã xác nhận mọi ca trong tệp.

## 6. Thiết kế phép so sánh

### 6.1. So sánh theo hợp đồng, không theo ảnh chụp tùy ý

| Thành phần | Cách so sánh đề xuất | Lưu ý |
|---|---|---|
| Mã kết quả | bằng đúng mã đã thống nhất | không thay mã bằng câu thông báo hiển thị |
| Hành động tiếp theo | bằng đúng hành động | cùng nhãn lỗi nhưng hành động khác có thể gây sai quy trình |
| Cấp duyệt | bằng đúng cấp hoặc `null` | chỉ so cấp khi ca được định tuyến là chưa đủ |
| Số tiền | bằng giá trị chính xác theo đồng | không dùng sai số phần trăm để bỏ qua chênh lệch tiền |
| Trường bắt buộc | có trường và đúng kiểu | trường vắng không mặc nhiên tương đương trường có `null` |
| Danh sách | theo thứ tự, đa tập hoặc tập đã định nghĩa | không tự sắp xếp rồi loại trùng nếu trùng có ý nghĩa |
| Ngày giờ | cùng ý nghĩa mốc, múi giờ và độ chính xác | không so chuỗi hiển thị nếu hợp đồng so thời điểm |
| Thông báo cho người dùng | theo yêu cầu nội dung hoặc mã mẫu đã chốt | không bắt lỗi chỉ vì khác dấu câu khi đó không phải tiêu chí |

Bộ so sánh cũng là một thành phần cần được kiểm tra. Nếu nó chỉ so `code`, nhiều ca có cấp rò rỉ vẫn có thể được báo đạt. Nếu nó tự làm tròn tiền, một lỗi số thập phân có thể bị che đi.

### 6.2. Chuẩn hóa được phép phải có giới hạn

Có thể chuẩn hóa `H` trong bảng minh họa thành `DEPARTMENT_HEAD` vì đây là quy ước được công bố. Không tự chuẩn hóa `DIRECTOR` và `DEPARTMENT_HEAD` thành cùng một nhóm “người duyệt”.

Thứ tự khóa trong một context thường không phải khác biệt nghiệp vụ; thiếu trường hoặc khác giá trị lại có thể là khác biệt. Nếu đầu ra là danh sách các cấp theo thứ tự ưu tiên, thứ tự phần tử có ý nghĩa. Quy tắc so sánh phải được ghi trước khi xem kết quả, không chọn lại sau để loại bớt sai lệch.

### 6.3. Đầu ra giống nhau vẫn cần xem chẩn đoán và điều kiện thực hiện

Một bảng dùng hit policy `U` có hai dòng cùng khớp là vấn đề ngay cả khi hai dòng trả cùng nhãn, vì hợp đồng `U` yêu cầu duy nhất một dòng khớp. Không xem một giá trị do lớp bọc lấy tùy ý là kết quả hợp lệ.

Nếu mô hình trả `DOCS_MISSING` nhưng ứng dụng đã phát sinh tác vụ duyệt, đối chiếu đầu ra mô hình có thể đạt trong khi kiểm tra quy trình tích hợp không đạt. Ghi rõ tầng nào được kiểm tra. Khi hành động bên ngoài thuộc tiêu chí chấp nhận, cần thu cả bằng chứng hành động hoặc không phát sinh hành động.

Trace như dòng khớp, quyết định phụ đã gọi hoặc phiên bản tri thức giúp chẩn đoán. Không nên coi số dòng khớp phải giống hệt mô hình cũ nếu mô hình đã được phân rã hợp lệ và hợp đồng hành vi không đổi. Chỉ áp tiêu chí về trace khi nó là yêu cầu đã được xác lập.

## 7. Thực hiện một lượt đối chiếu có thể tái hiện

### 7.1. Chốt đối tượng trước khi chạy

Ghi nhận tối thiểu:

```text
runId:
modelId và modelVersion:
phiên bản phụ thuộc/BKM hoặc gói mô hình:
engine và phiên bản:
chế độ/ngôn ngữ biểu thức:
inputMappingVersion:
caseSetVersion:
expectedResultsVersion:
comparisonContractVersion:
môi trường và cấu hình liên quan:
thời điểm chạy, người hoặc tác vụ chạy:
```

Không chỉ ghi tên tệp `approval.dmn` nếu nội dung có thể thay đổi. Dùng mã phiên bản hoặc định danh nội dung ổn định theo công cụ dự án. Nếu engine gọi các mô hình hoặc cấu hình phụ thuộc bên ngoài, ghi cả những phần ảnh hưởng đầu ra.

### 7.2. Giữ đầu vào và bối cảnh giống nhau

Trước mỗi ca:

1. Kiểm tra mã ca, phiên bản nguồn và kết quả mong đợi được dùng.
2. Gửi đúng kiểu, đơn vị và trạng thái đầu vào đã xác nhận.
3. Cố định các dữ kiện phụ thuộc như thời điểm tham chiếu, phiên bản danh mục và ảnh chụp lịch sử khi có ảnh hưởng.
4. Khôi phục trạng thái hoặc cô lập ca nếu lần chạy có ghi dữ liệu ngoài mô hình.
5. Không dùng dữ liệu của ca trước làm trạng thái ban đầu của ca sau trừ khi đó là chuỗi sự kiện đã được đặc tả.

Ví dụ C05 gửi chuỗi `"20000000"`, còn C10 gửi số `20000000`. Nếu lớp chạy tự chuyển cả hai về số, phải ghi việc đó và xác định đang kiểm tra lớp chuyển đổi hay kiểm tra trực tiếp mô hình. Không kết luận mô hình xử lý đúng sai kiểu khi nó chưa hề nhận kiểu sai.

### 7.3. Thu đủ bằng chứng

Với mỗi ca, lưu:

- đầu vào thực gửi và dữ liệu bối cảnh;
- kết quả mong đợi cùng trạng thái xác nhận;
- đầu ra thực nhận nguyên bản, trạng thái đánh giá và chẩn đoán;
- kết quả sau bước ánh xạ hoặc chuẩn hóa, nếu có;
- chênh lệch theo từng trường;
- trace hữu ích để tìm nguyên nhân;
- định danh phiên bản và lần chạy.

Đầu ra nguyên bản giúp phát hiện lỗi ở bộ so sánh hoặc lớp ánh xạ. Không chỉ giữ ảnh chụp chữ “PASS” vì không thể xem lại mô hình đã trả gì khi tranh luận.

### 7.4. Trạng thái đối chiếu đề xuất

| Trạng thái | Khi dùng | Có tính là ca đã khớp chuẩn không? |
|---|---|---|
| `MATCH` | chạy thành công, có chuẩn đã chốt, đủ trường đúng theo hợp đồng | có |
| `MISMATCH` | có chuẩn đã chốt, kết quả hoặc hành vi khác chuẩn | không |
| `EXECUTION_ERROR` | không có kết quả đánh giá hợp lệ do lỗi chạy/cấu hình | không |
| `ORACLE_PENDING` | chưa có kết quả mong đợi được xác nhận cho phạm vi ca | không |
| `NOT_RUN` | chưa thực hiện ca trong lượt chạy | không |

Ca có `INVALID_AMOUNT` đúng như chuẩn vẫn là `MATCH`. Ca `ORACLE_PENDING` không tự biến thành `MISMATCH`, vì chưa có chuẩn để kết luận mô hình sai. Nó cũng không được tính là đạt. Tên trạng thái có thể khác giữa các dự án, nhưng cách đếm phải được công bố.

## 8. Đọc một báo cáo đối chiếu giả lập

### 8.1. Phạm vi báo cáo

Giả sử một nhóm đang chuẩn bị đối chiếu một phiên bản mô hình và chọn 11 ca từ bảng C01–C15 để minh họa. Trong tình huống báo cáo giả lập này, các chuẩn của những ca so sánh đã được chốt; riêng C08 còn chờ xác nhận cách xử lý `UNKNOWN`. Các kết quả “thực nhận” dưới đây là dữ liệu giả lập để học phân tích sai lệch, không phải log của một engine đã chạy.

| Ca | Kết quả mong đợi chính | Kết quả mô hình giả lập | Trạng thái |
|---|---|---|---|
| C01 | sai tiền, không có cấp | đủ ba trường đúng | `MATCH` |
| C02 | sai tiền trước, không có cấp | đủ ba trường đúng | `MATCH` |
| C03 | số tiền lẻ bị từ chối | `ROUTABLE`, `ROUTE`, `DEPARTMENT_HEAD` | `MISMATCH` |
| C06 | bổ sung chứng từ, cấp `null` | `DOCS_MISSING`, `RETURN_FOR_DOCS`, nhưng cấp `DEPARTMENT_HEAD` | `MISMATCH` |
| C07 | bổ sung chứng từ, cấp `null` | `ROUTABLE`, `ROUTE`, `DIRECTOR` | `MISMATCH` |
| C09 | được định tuyến đến trưởng bộ phận | đủ ba trường đúng | `MATCH` |
| C10 | được định tuyến đến giám đốc | `ROUTABLE`, `ROUTE`, `DEPARTMENT_HEAD` | `MISMATCH` |
| C11 | được định tuyến đến giám đốc | đủ ba trường đúng | `MATCH` |
| C14 | cần xác minh chứng từ | lỗi tải gói mô hình, không có kết quả nghiệp vụ hợp lệ | `EXECUTION_ERROR` |
| C08 | cách xử lý `UNKNOWN` còn chờ xác nhận trong tình huống báo cáo | chưa dùng để kết luận nghiệp vụ | `ORACLE_PENDING` |
| C12 | được định tuyến đến trưởng bộ phận | chưa chạy | `NOT_RUN` |

Đây là phạm vi 11 ca của báo cáo minh họa, không phải kết quả toàn bộ 15 ca trong bộ đề. Không đánh dấu những ca không xuất hiện là đã chạy.

### 8.2. Điều có thể và chưa thể kết luận

Có tám ca đã chạy thành công và có chuẩn để so sánh: bốn `MATCH`, bốn `MISMATCH`. Tỷ lệ khớp trong tập so sánh được là `4 / 8 = 50%`.

Báo cáo phải trình bày thêm một lỗi chạy, một ca chờ chuẩn và một ca chưa chạy. Chỉ ghi “50% đạt” mà không công bố các nhóm này có thể che phần chưa được kiểm tra. Cũng không gọi `4 / 11` là tỷ lệ khớp trên các ca so sánh được; mẫu số đã mang ý nghĩa khác.

Tập ca được chủ động chọn để làm lộ lỗi và không phải mẫu ngẫu nhiên đại diện cho lưu lượng thật. Do đó `50%` không phải ước lượng rằng một nửa phiếu sản xuất sẽ sai. Ngay cả khi cả 15 ca khớp, vẫn chỉ có bằng chứng cho tập và điều kiện đã kiểm tra, chưa phải chứng minh toàn bộ miền đầu vào.

### 8.3. Phân tích bốn sai lệch

**C03 — tiền lẻ đi vào nhánh định tuyến.** Các khả năng cần kiểm tra gồm thiếu kiểm tra số nguyên, lớp ánh xạ đã làm tròn hoặc mô hình dùng một giá trị khác đầu vào dự kiến. Chưa đủ căn cứ để kết luận lỗi nằm trong FEEL chỉ từ đầu ra.

**C06 — nhãn bổ sung đúng nhưng cấp vẫn có.** Đây là sai lệch toàn hợp đồng, không phải khác biệt hiển thị. Cần kiểm tra cấu trúc đầu ra, nhánh cấp có bị tính độc lập không, hoặc lớp bọc có giữ lại cấp từ ca trước không.

**C07 — đúng ngưỡng nhưng thiếu chứng từ vẫn được chọn cấp.** Có thể logic xét ngưỡng trước chứng từ hoặc điều kiện đủ chứng từ chưa được áp dụng cho nhánh giám đốc. Cần đối chiếu thứ tự và điều kiện gọi, không chỉ sửa dòng đúng 20 triệu.

**C10 — đúng 20 triệu trả trưởng bộ phận.** Đây là ca phân biệt cách dùng `<` và `<=`, hoặc `>=` và `>`. Cũng cần xác minh số tiền và phiên bản thực chạy trước khi sửa mô hình.

Bốn quan sát là bốn sai lệch theo ca. Một lỗi gốc có thể làm nhiều ca sai; một ca cũng có thể bị nhiều lỗi gốc tác động. Không mặc nhiên báo “có bốn lỗi mô hình” khi mới có bốn ca không khớp.

## 9. Phân loại nguyên nhân mà không thay chuẩn tùy tiện

### 9.1. Nhóm nguyên nhân

| Nhóm | Ví dụ | Hướng xử lý |
|---|---|---|
| Mô hình | thiếu kiểm tra số nguyên; sai toán tử biên; sai điều kiện gọi | sửa logic, rà phần bị ảnh hưởng và chạy lại |
| Dữ liệu/ánh xạ | gửi số triệu thay vì đồng; làm tròn; mã chứng từ đổi nghĩa | sửa hợp đồng hoặc ánh xạ, xác minh đầu vào thực |
| Phiên bản/cấu hình | chạy mô hình cũ hoặc phụ thuộc sai | sửa cấu hình, xác nhận định danh và chạy lại |
| Kết quả chuẩn | chuyên gia đọc thiếu tiền đề hoặc chuẩn gắn nhầm nguồn | rà lại nguồn, xin xác nhận sửa chuẩn và giữ lịch sử |
| Bộ so sánh | bỏ qua trường cấp, coi `null` là chuỗi rỗng | sửa bộ so sánh, đánh giá lại báo cáo bị ảnh hưởng |
| Môi trường/thực thi | không tải được mô hình hoặc thiếu dịch vụ phụ thuộc | khôi phục môi trường, không gán lỗi nghiệp vụ |
| Tích hợp/quy trình | mô hình đúng nhưng ứng dụng dùng sai trường hoặc tạo tác vụ không được phép | kiểm tra luồng tích hợp và bằng chứng hành động |

Phân loại là công việc tìm nguyên nhân, không phải cách giảm số ca không đạt. Giữ kết quả quan sát ban đầu và cập nhật kết luận phân tích riêng.

### 9.2. Hồ sơ sai lệch tối thiểu

```text
issueId:
caseId, caseSetVersion, expectedResultsVersion:
runId, modelVersion, engineVersion:
nguồn quy tắc và phạm vi:
đầu vào thực gửi:
kết quả mong đợi và người/phạm vi xác nhận:
đầu ra nguyên bản và chẩn đoán:
các trường khác nhau:
hành vi bên ngoài nếu thuộc phạm vi:
khả năng tái hiện và dữ liệu bối cảnh:
nhóm nguyên nhân hiện tại: chưa kết luận / ...
người phân tích, người giải quyết và điều kiện đóng:
```

Ví dụ C06 cần ghi cả `targetLevel` không mong đợi. Nếu chỉ ghi “thiếu chứng từ không xử lý đúng”, người sửa có thể thay câu thông báo trong khi cấp vẫn rò rỉ.

### 9.3. Nếu kết quả chuẩn thực sự sai

Có thể sửa chuẩn, nhưng cần:

1. chỉ ra nguồn hoặc dữ kiện nào chứng minh đáp án cũ sai;
2. xác định các ca và báo cáo bị ảnh hưởng;
3. xin xác nhận kết quả mới từ người đúng phạm vi;
4. tạo phiên bản chuẩn mới, lưu giá trị cũ và lý do thay;
5. đối chiếu lại mô hình với chuẩn mới, giữ báo cáo cũ gắn phiên bản cũ.

Không đổi expected thành actual chỉ vì mô hình đang trả actual. Không xóa ca khó, đổi kiểu đầu vào hoặc thu hẹp bộ so sánh mà không có căn cứ và đánh giá tác động.

### 9.4. Nếu chuyên gia bất đồng

Giả sử một chuyên gia chọn trưởng bộ phận cho `20000000`, người khác chọn giám đốc. Dữ kiện của bài nói “giám đốc duyệt từ 20 triệu”, nên cần đối chiếu cách hiểu điểm biên với nguồn này. Không giải quyết bằng bỏ phiếu đa số nếu nguồn và thẩm quyền đã quy định kết quả.

Nếu nguồn thật chưa rõ hoặc có hai nguồn mâu thuẫn, giữ ca ở trạng thái chờ chốt chuẩn, ghi các cách hiểu và yêu cầu người có quyền giải thích hoặc quyết định trong phạm vi. Kết luận cần gắn nguồn, thời kỳ và loại phiếu; hai đáp án có thể cùng đúng cho hai bối cảnh khác nhau.

Chuyên gia xác nhận đúng một ca không có nghĩa đã phê duyệt toàn bộ mô hình hoặc việc phát hành. Chấp nhận phiên bản cần phạm vi và điều kiện riêng theo quản trị của tổ chức.

## 10. Chạy lại, giữ bộ ca và chấp nhận một phiên bản

### 10.1. Chọn phạm vi chạy lại theo phần bị ảnh hưởng

Sau sửa lỗi, chạy lại ca đã không khớp và các ca liên quan đến logic hoặc ánh xạ được sửa. Ví dụ sửa ngưỡng cần xem `19999999`, `20000000`, `20000001`; sửa điều kiện chứng từ phải xem cả phiếu dưới và từ ngưỡng, cùng trường hợp tiền sai.

Nếu sửa lớp ánh xạ tiền, các ca số lẻ, chuỗi, `0`, số âm và đơn vị cần được xem lại. Nếu sửa bộ so sánh, các báo cáo đã dùng bộ đó có thể cần được tính lại. Không chỉ chạy một ca vừa sửa rồi tuyên bố toàn bộ bộ quyết định đã đúng.

### 10.2. Dùng bộ chuẩn cho hồi quy

Bộ ca đã xác nhận có thể trở thành bộ hồi quy để phát hiện thay đổi hành vi ngoài dự kiến. Cần giữ liên kết giữa chuẩn và phiên bản nguồn quy tắc.

Nếu ngưỡng thật được thay đổi theo quyết định có thẩm quyền, kết quả mong đợi của một số ca sẽ đổi có chủ ý. Khi đó:

- giữ bộ ca và chuẩn cũ cho thời kỳ cũ;
- tạo chuẩn mới cho thời kỳ mới;
- bổ sung ca chọn đúng phiên bản theo mốc hiệu lực nếu hệ thống có yêu cầu đó;
- không gọi mọi khác biệt với bản cũ là lỗi;
- không dùng cùng mã phiên bản chuẩn cho hai kết quả mâu thuẫn.

### 10.3. Điều kiện chấp nhận đề xuất

Tổ chức cần thống nhất điều kiện trước khi xem kết quả. Một ví dụ đề xuất:

- các ca bắt buộc về tiền, chứng từ và ngưỡng đã có chuẩn được xác nhận;
- các ca đó chạy thành công và khớp toàn bộ hợp đồng đầu ra;
- không còn lỗi kỹ thuật hoặc sai lệch chưa giải quyết trong phạm vi được xác định là điều kiện chấp nhận;
- ca chưa chốt chuẩn, chưa chạy hoặc nằm ngoài phạm vi được công bố rõ;
- người có quyền xem đủ bằng chứng và xác nhận đúng phiên bản, phạm vi, điều kiện còn lại.

Không gán một tỷ lệ đạt chung như `95%` rồi tự cho phép bỏ qua ca sai tiền hoặc thiếu chứng từ vẫn được định tuyến. Tỷ lệ chỉ là tổng hợp; mức ảnh hưởng và điều kiện bắt buộc phải được xác định riêng.

Cả bộ ca khớp cũng không tự cấp quyền phát hành. Kiểm thử mô hình, xác nhận nghiệp vụ, cho phép quy tắc có hiệu lực và triển khai phần mềm là những hành động có thể do các vai trò khác nhau thực hiện.

## 11. Kết nối với đo lường vận hành

### 11.1. Tỷ lệ khớp chuẩn khác tỷ lệ sai cấp thực tế

Tỷ lệ khớp chuẩn trong một bộ ca kiểm thử chủ động đo mô hình đối với bộ đó. Tỷ lệ sai cấp vận hành đo các phiếu thật hoặc dữ liệu vận hành trong một khoảng thời gian. Không dùng `50%` ở báo cáo giả lập mục 8 làm tỷ lệ sai cấp của doanh nghiệp.

Định nghĩa vận hành đề xuất cho tình huống:

```text
Tỷ lệ sai cấp lần đầu =
  số phiếu hợp lệ, đủ chứng từ định tuyến sai ngay lần đầu
  / số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu × 100%
```

Ví dụ một tập vận hành giả lập riêng có bốn phiếu hợp lệ, đủ chứng từ, một phiếu đúng `20000000` bị đưa đến trưởng bộ phận. Tỷ lệ sai cấp là `1 / 4 = 25%`. Tập này độc lập với các ca C01–C15 và báo cáo 11 ca; không cộng dồn các mẫu số.

Nếu có phiếu thiếu chứng từ vẫn được chọn cấp, ghi thành vi phạm tiếp nhận riêng. Không thêm nó vào mẫu số các phiếu đủ điều kiện. Nếu thiếu log cấp lần đầu, báo phần chưa xác định và độ bao phủ, không tự coi là đúng.

### 11.2. Đối chiếu cách tính thời gian chờ

Một chuyên gia vận hành cần xác nhận mốc nào có nghĩa “vào hàng đợi” và mốc nào là “bắt đầu xử lý”. Quy tắc đo đề xuất:

```text
Chờ đã kết thúc = bắt đầu xử lý − vào hàng đợi cấp duyệt
Tuổi hàng đợi mở = mốc báo cáo − vào hàng đợi cấp duyệt
```

Hàng đợi cấp duyệt bắt đầu khi phiếu đã hợp lệ và đủ chứng từ. Thời điểm phê duyệt xong không thay cho thời điểm bắt đầu xử lý.

Hai ca đo giả lập, cùng ngày và múi giờ:

| Ca đo | Vào hàng đợi | Bắt đầu xử lý | Mốc báo cáo | Kết quả chuẩn đề xuất |
|---|---|---|---|---|
| W1 | 08:00 | 08:30 | 11:00 | chờ đã kết thúc `30` phút |
| W2 | 08:10 | chưa bắt đầu, trạng thái mở đã xác nhận | 11:00 | tuổi mở `170` phút; chờ đã kết thúc chưa có |

Nếu hệ thống trả W2 chờ `0` phút, nó không khớp cách đo đã nêu. Nếu chỉ thiếu timestamp mà chưa biết trạng thái, chưa được tự kết luận là đang mở. Mô hình đúng cấp nhưng báo cáo thời gian dùng sai mốc vẫn chưa đáp ứng toàn bộ yêu cầu đo.

### 11.3. Điều không được suy từ một lượt đối chiếu

Một bộ ca khớp không chứng minh đã giảm chờ. Giảm chờ cần dữ liệu trước/sau và khả năng so sánh phù hợp. Nó cũng không chứng minh người dùng thực tế không chuyển cấp thủ công hoặc hệ thống luôn gọi đúng phiên bản.

Ngược lại, một ca vận hành sai là dữ liệu có ích để bổ sung bộ ca đã xác nhận. Cần xác minh dữ kiện và nguyên nhân trước, không lấy log sản xuất làm chuẩn một cách tự động.

## 12. Đối chiếu kết quả trong các tình huống độc lập

### 12.1. Hoàn tiền: kết quả cuối đúng chưa đủ

Dữ liệu giả lập: đơn hàng `900000` đồng, hai lần hoàn gốc R1 `300000`, R2 `200000`; yêu cầu R2 gửi lại với cùng mã. Giả định hai lần hoàn gốc đều được ghi nhận thành công và không có giao dịch khác trong phạm vi ảnh chụp.

Bộ chuẩn đề xuất cho một chuỗi có trạng thái:

| Bước | Bản tin | Kết quả tiền sau bước | Điều cần đối chiếu thêm |
|---|---|---:|---|
| 1 | R1, `300000` | `600000` | ghi nhận đúng một lần hoàn R1 |
| 2 | R2, `200000` | `400000` | ghi nhận đúng một lần hoàn R2 |
| 3 | gửi lại R2, `200000` | vẫn `400000` | nhận diện bản trùng, không tạo lần hoàn thứ ba |

Chuyên gia cần xác nhận cách nhận diện mã yêu cầu, trạng thái đã ghi nhận và phạm vi số dư. Hai yêu cầu có cùng số tiền không tự là bản trùng; bản trùng được xác định theo hợp đồng khóa.

Nếu chỉ so số dư cuối `400000`, có thể bỏ qua trường hợp hệ thống đã trừ lặp rồi bù lại, hoặc gửi hai thông báo có tác động không mong muốn. Khi yêu cầu có chống lặp, đối chiếu cả số giao dịch, mã liên quan và hành động phát sinh theo tiêu chí đã chốt.

Mô hình có thể trả quyết định “bản trùng” nhưng hệ thống ghi sổ vẫn xử lý hai lần nếu cơ chế thực thi không bảo đảm. Khi đó ca mô hình và ca tích hợp cần được phân biệt. Không gọi một biểu thức FEEL là cơ chế khóa giao dịch.

### 12.2. Fit-Gap: so cả kết luận và căn cứ

Dùng hai phương án CRM giả lập `CRM_A`, `CRM_B`, không hàm ý tính năng của sản phẩm thật. Một bộ ca đề xuất:

| Yêu cầu giả lập | Bằng chứng đầu vào | Kết quả cần chuyên gia xác nhận |
|---|---|---|
| CRM-R1 | A có bằng chứng phù hợp; B chưa đủ bằng chứng | A `FIT`, B `UNKNOWN` |
| CRM-R2 | A đã xác định chênh lệch; B có bằng chứng phù hợp | A `GAP`, B `FIT` |

Một mô hình đổi B từ `UNKNOWN` sang `GAP` không khớp cách hiểu này. Nếu tổ chức có quy tắc hết hạn chứng minh thì bị loại, cần thêm mốc thời gian và mã lý do loại riêng. Không sửa chuẩn chỉ để có một bảng hai giá trị đầy đủ.

Ngoài nhãn, chuyên gia có thể cần xác nhận yêu cầu, bằng chứng, giả định và phạm vi tính năng. Nhãn `FIT` cho một yêu cầu khác hoặc một phiên bản khác không đủ làm căn cứ.

### 12.3. Lựa chọn nhà cung cấp: điều kiện trước điểm

Dùng ba hồ sơ độc lập với hai CRM:

| Hồ sơ giả lập | Đã chứng minh đủ điều kiện? | Điểm sau khi được phép chấm |
|---|---|---:|
| NCC_1 | có | `82` |
| NCC_2 | chưa chứng minh đủ | chưa chấm |
| NCC_3 | có | `74` |

Kết quả chuẩn đề xuất: NCC_2 bị loại khỏi vòng chấm hiện tại trước khi tính điểm; NCC_1 và NCC_3 mới đi vào bước điểm. Không gán NCC_2 điểm `0` rồi xem là một hồ sơ đã chấm. Chưa chấm và đã chấm bằng không là hai trạng thái khác nhau.

Nếu mô hình cuối cùng vẫn chọn NCC_1 nhưng đã chấm NCC_2 trái điều kiện, việc chỉ so tên bên được chọn sẽ bỏ sót sai lệch trình tự. Cần so trạng thái đủ điều kiện, có được chấm hay không, điểm và kết quả xếp hạng trong đúng phạm vi đã được xác nhận.

Không chuyển điểm hoặc kết luận Fit-Gap của hai CRM sang ba hồ sơ này. Một bộ chuẩn phải giữ đúng dữ kiện của từng bài thực hành.

### 12.4. API giao hàng: đối chiếu theo cặp mã và chuỗi nhận

Giả định bổ sung cho bài: nguồn có thẩm quyền cung cấp danh sách kỳ vọng cho vận đơn WB001 gồm E1, E2, E3 theo thứ tự nghiệp vụ 1, 2, 3. Bản tin được nhận là E1, E3, gửi lại E3, rồi E2.

Bộ chuẩn cần xét theo từng bước:

- sau E1: đã thấy một mã sự kiện duy nhất cho WB001;
- sau E3: đã thấy E1 và E3, còn E2 chưa nhận; chưa đủ căn cứ kết luận thất lạc;
- sau bản gửi lại E3: số mã duy nhất không tăng, không xử lý thêm một sự kiện nghiệp vụ;
- sau E2 đến muộn: có đủ ba mã duy nhất, cần đối soát lại theo thứ tự nghiệp vụ đã được hợp đồng quy định.

Khóa đối chiếu là `(waybillId, eventId)`, không chỉ mã sự kiện nếu mã chỉ duy nhất trong từng vận đơn. Sự kiện đến sau cùng theo thời điểm tiếp nhận không tự là trạng thái nghiệp vụ mới nhất.

Nếu E2 không đến sau một thời hạn chờ đã được thống nhất, bộ ca có thể yêu cầu trạng thái nghi thất lạc và hành động đối soát với nguồn. Muốn xác nhận chuẩn cho ca này, phải có mốc chờ, ảnh chụp nhận và danh sách kỳ vọng. Không dùng `eventId = null` để mô tả một sự kiện hoàn toàn chưa nhận được; đó là một bản ghi đã nhận nhưng thiếu mã.

Một kết quả cuối cho biết “đã nhận đủ” có thể giống nhau giữa hệ thống đúng và hệ thống đã xử lý E3 hai lần. Do đó đối chiếu cả số lần xử lý, bản trùng, khoảng trống từng thời điểm và hành động ngoài mô hình khi chúng thuộc tiêu chí chấp nhận.

## 13. Mẫu báo cáo cho người xem không tham gia lần chạy

```text
Mục đích và phạm vi:
  quyết định, quy tắc nguồn, loại dữ liệu và phần ngoài phạm vi.
Phiên bản:
  mô hình, phụ thuộc, engine, ánh xạ, bộ ca, kết quả chuẩn, hợp đồng so sánh.
Căn cứ chuẩn:
  người xác nhận, phạm vi, thời điểm và nơi lưu bằng chứng.
Tổng hợp trạng thái:
  MATCH / MISMATCH / EXECUTION_ERROR / ORACLE_PENDING / NOT_RUN.
Định nghĩa tỷ lệ:
  tử số, mẫu số, tập dữ liệu và các trường hợp không đưa vào tỷ lệ.
Sai lệch cần xử lý:
  ca, trường khác nhau, ảnh hưởng, bằng chứng và trạng thái nguyên nhân.
Phần chưa đủ căn cứ:
  ca thiếu chuẩn, thiếu dữ liệu, chưa chạy hoặc lỗi môi trường.
Kết luận đề xuất:
  điều gì được bằng chứng hỗ trợ, điều gì chưa được kết luận.
Hành động tiếp theo:
  người xử lý, điều kiện đóng và phạm vi chạy lại.
Xác nhận/chấp nhận:
  người có quyền, đúng phiên bản, phạm vi và điều kiện theo quy trình tổ chức.
```

Báo cáo cần giữ kết quả ban đầu, lần chạy sau sửa và mối liên hệ giữa chúng. Không ghi đè lịch sử thành một bảng toàn màu xanh rồi mất khả năng thấy lỗi từng tồn tại và cách đã giải quyết.

Kết luận nên cụ thể, chẳng hạn: “Các ca bắt buộc về tiền, chứng từ và ngưỡng của phiên bản X đã khớp chuẩn Y trong môi trường Z; ca thiếu dữ liệu A chưa được dùng để chấp nhận phạm vi B”. Không dùng “mô hình hoàn toàn chính xác” chỉ từ một bộ hữu hạn.

## 14. Bài tập

### Bài 1 — Lập kết quả mong đợi trước khi xem mô hình

Theo dữ kiện của tình huống chính, xác định cả ba trường `code`, `nextAction`, `targetLevel` cho:

1. `amount = 20000000`, chứng từ `FULL`;
2. `amount = 20000000`, chứng từ `MISSING`;
3. `amount = 12500000.50`, chứng từ `FULL`;
4. `amount = 0`, chứng từ `MISSING`.

Ghi lý do theo quy tắc nguồn. Nêu thông tin nào cần có để một chuyên gia xác nhận đúng phiên bản các ca này.

### Bài 2 — Cùng mã nhưng chưa khớp

Kết quả mong đợi:

```json
{"code":"DOCS_MISSING","nextAction":"RETURN_FOR_DOCS","targetLevel":null}
```

Kết quả mô hình:

```json
{"code":"DOCS_MISSING","nextAction":"RETURN_FOR_DOCS","targetLevel":"DIRECTOR"}
```

Một bộ so sánh chỉ xét `code` báo đạt. Hãy phân loại ca, nêu lỗi của bộ so sánh và hai khả năng cần điều tra ở mô hình hoặc lớp bọc. Nếu chưa có bằng chứng ứng dụng thực sự tạo tác vụ duyệt, có được khẳng định đã định tuyến sai trong vận hành không?

### Bài 3 — Đếm đúng trạng thái

Dùng báo cáo 11 ca ở mục 8:

1. đếm `MATCH`, `MISMATCH`, `EXECUTION_ERROR`, `ORACLE_PENDING`, `NOT_RUN`;
2. tính tỷ lệ khớp trong tập có chuẩn và chạy thành công;
3. giải thích vì sao không được công bố đây là độ chính xác sản xuất;
4. mô tả bằng chứng cần thêm trước khi xem C08 là ca đạt hoặc không đạt.

### Bài 4 — Tranh luận về chuẩn và sửa đổi

Mô hình trả trưởng bộ phận cho đúng `20000000`. Một chuyên gia yêu cầu sửa chuẩn theo mô hình vì “trước đây vẫn làm thế”; nguồn đang áp dụng của bài nói giám đốc từ 20 triệu.

Nêu cách xử lý, phân biệt log cũ với quy tắc có thẩm quyền và mô tả khi nào được sửa kết quả chuẩn. Nếu phát hiện thật sự dùng nhầm phiên bản nguồn, báo cáo cũ phải được xử lý thế nào?

### Bài 5 — Đối chiếu theo chuỗi và đo lường

1. Với đơn `900000`, hai lần hoàn `300000` và `200000`, R2 gửi trùng: ghi số dư sau ba bản tin và bằng chứng ngoài số dư cần xem.
2. Với WB001 nhận E1, E3, E3, E2: nêu kết quả từng bước và dữ kiện cần để kết luận nghi thất lạc nếu E2 không đến.
3. Với tập vận hành riêng bốn phiếu đủ điều kiện có một ca sai cấp: tính tỷ lệ sai cấp; phân biệt với tỷ lệ khớp bộ ca.
4. Phiếu vào hàng đợi 08:10, còn mở tại 11:00: cần trả thời gian nào, và vì sao không trả chờ đã kết thúc bằng `0`?

## 15. Tự đối chiếu đáp án

### Đáp án Bài 1

| Ca | `code` | `nextAction` | `targetLevel` | Lý do |
|---|---|---|---|---|
| 1 | `ROUTABLE` | `ROUTE` | `DIRECTOR` | đủ điều kiện; “từ” bao gồm đúng 20 triệu |
| 2 | `DOCS_MISSING` | `RETURN_FOR_DOCS` | `null` | thiếu chứng từ nên chưa chọn cấp |
| 3 | `INVALID_AMOUNT` | `FIX_AMOUNT` | `null` | số tiền không nguyên; không làm tròn để tiếp tục |
| 4 | `INVALID_AMOUNT` | `FIX_AMOUNT` | `null` | số tiền không dương, bước tiền đi trước chứng từ |

Để xác nhận, cần nguồn và phiên bản có hiệu lực, phạm vi loại phiếu, đơn vị đồng, ý nghĩa `FULL/MISSING`, hợp đồng đầu ra, mã và phiên bản ca. Lưu người xác nhận, phạm vi, thời điểm và bằng chứng; không chỉ ghi “chuyên gia đã xem”.

### Đáp án Bài 2

Ca là `MISMATCH` vì trường cấp khác chuẩn. Bộ so sánh đã bỏ qua một trường có ý nghĩa hành động. Cần điều tra nhánh cấp được tính độc lập dù chứng từ thiếu, hoặc lớp bọc giữ giá trị cũ/ánh xạ sai. Có thể còn nguyên nhân khác cần kiểm chứng bằng đầu vào và trace.

Chưa được khẳng định một tác vụ duyệt đã phát sinh nếu mới có đầu ra mô hình. Có thể kết luận đầu ra vi phạm hợp đồng và có khả năng dẫn đến hành động sai; cần bằng chứng tích hợp để kết luận hành vi vận hành.

### Đáp án Bài 3

Có bốn `MATCH`, bốn `MISMATCH`, một `EXECUTION_ERROR`, một `ORACLE_PENDING`, một `NOT_RUN`. Tập so sánh được có tám ca; tỷ lệ khớp là `4 / 8 = 50%`.

Tập ca được chọn có chủ đích để phân biệt quy tắc, không đại diện tần suất sản xuất. Lỗi chạy và các ca chưa đủ điều kiện kết luận vẫn phải báo riêng. C08 cần kết quả mong đợi được người đúng phạm vi xác nhận theo nguồn, phiên bản và hợp đồng; sau đó chạy với đúng đầu vào và thu đủ bằng chứng trước khi phân loại.

### Đáp án Bài 4

Giữ quan sát mô hình và ghi tranh luận. Đối chiếu nguồn “từ 20 triệu” và phạm vi áp dụng; trong tình huống này đúng 20 triệu phải là giám đốc. Lịch sử “vẫn làm thế” có thể cho thấy hành vi cũ hoặc lỗi tồn tại lâu, chưa phải căn cứ tự động sửa chuẩn.

Chỉ sửa chuẩn khi có bằng chứng nguồn/dữ kiện cũ sai hoặc quy tắc đã được thay đổi bởi người có quyền. Cần lưu kết quả cũ, lý do, người xác nhận, phiên bản mới và các ca bị ảnh hưởng. Nếu dùng nhầm nguồn, đánh giá lại kết luận báo cáo cũ, ghi rõ phạm vi không còn phù hợp và chạy lại theo chuẩn đúng; không xóa lịch sử.

### Đáp án Bài 5

Số dư sau R1 là `600000`; sau R2 là `400000`; sau bản gửi lại R2 vẫn là `400000`. Cần xem mã yêu cầu, số giao dịch được ghi, trạng thái hạch toán và hành động phát sinh để chắc chắn không xử lý lặp. Hai lần hoàn gốc là hai khoản khác nhau; bản gửi lại không tạo khoản thứ ba.

Với API: sau E1 biết một sự kiện; sau E3 còn E2 chưa nhận; bản E3 gửi lại không tăng số sự kiện duy nhất; E2 đến muộn khép khoảng trống theo nguồn kỳ vọng. Để nghi thất lạc cần danh sách kỳ vọng, phạm vi cặp mã, mốc nhận và thời hạn chờ đã được thống nhất. Không kết luận thất lạc chỉ vì một bản đến trước bản khác.

Tỷ lệ sai cấp của tập vận hành riêng là `1 / 4 = 25%`. Nó dùng phiếu đủ điều kiện trong vận hành, khác với tỷ lệ khớp của bộ ca kiểm thử. Phiếu đang mở từ 08:10 đến 11:00 có tuổi hàng đợi `170` phút; thời gian chờ đã kết thúc chưa xác định, nên không phải `0`.

## 16. Những lỗi làm mất giá trị của đối chiếu

| Lỗi | Vì sao không đủ bằng chứng? | Cách khắc phục |
|---|---|---|
| Chép actual thành expected | mô hình tự làm chuẩn cho chính nó | suy kết quả từ nguồn và xác nhận độc lập |
| Chuyên gia chỉ xem ảnh đầu ra | có thể bỏ qua tiền đề và nguồn | cung cấp đầu vào, quy tắc, lý do và phạm vi xác nhận |
| Chỉ so nhãn cuối | bỏ sót hành động hoặc cấp còn rò rỉ | so toàn hợp đồng và hành vi thuộc phạm vi |
| Chuẩn không gắn phiên bản | không biết áp dụng cho quy tắc nào | khóa nguồn, bộ ca và lịch sử xác nhận |
| Đổi chuỗi thành số trước ca sai kiểu mà không ghi | chưa kiểm tra đúng đối tượng dự định | tách kiểm tra mô hình và lớp chuyển đổi |
| Gọi lỗi engine là phiếu không hợp lệ | trộn lỗi kỹ thuật với kết quả nghiệp vụ | giữ trạng thái đánh giá và chẩn đoán riêng |
| Tính ca chờ chuẩn là đạt | chưa có căn cứ đối chiếu | báo `ORACLE_PENDING` và chốt chuẩn trước |
| Bỏ ca không chạy khỏi báo cáo | che phần chưa được kiểm tra | công bố trạng thái và mẫu số rõ ràng |
| Dùng tổng tỷ lệ để bỏ qua ca bắt buộc | tổng hợp che tác động lớn | chốt điều kiện chấp nhận theo quy tắc và phạm vi |
| Chỉ so trạng thái cuối của chuỗi | có thể bỏ sót xử lý lặp hoặc hành động sai giữa chừng | đối chiếu từng bước và dấu vết hành động |
| Coi bộ ca khớp là tự động được phát hành | kiểm thử không tự cấp thẩm quyền | giữ riêng xác nhận nghiệp vụ và cho phép phát hành |

Một lần đối chiếu có giá trị khi người khác có thể truy từ kết luận tới ca, từ ca tới nguồn và xác nhận, rồi tái hiện đầu ra trên đúng phiên bản. Với phần chưa rõ, trạng thái chưa kết luận là thông tin cần quản trị; không phải chỗ trống để điền một đáp án thuận tiện.