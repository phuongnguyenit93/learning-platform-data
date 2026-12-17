# Kết hợp literal expression với các boxed expression phù hợp

Một quyết định có thể chứa phép tính ngắn, các bước trung gian có tên, bảng phân loại và lời gọi logic dùng chung. Đưa tất cả vào một đoạn FEEL dài có thể làm người đọc khó tìm điều kiện quan trọng. Chia mọi phép toán nhỏ thành một decision riêng lại có thể làm mô hình rời rạc. BA cần chọn cách biểu diễn theo ý nghĩa logic, người đọc và khả năng kiểm chứng.

Literal expression cũng là một dạng boxed expression trong DMN. Vì vậy bài này không đặt hai khái niệm thành hai nhóm đối lập: mục tiêu là kết hợp biểu thức FEEL dạng văn bản với context, decision table, function, invocation và các dạng phù hợp khác để giải thích một quyết định rõ hơn.

Ví dụ xuyên suốt là phân luồng phiếu giả lập. Tên biến, mã kết quả và cấu trúc biểu thức được đề xuất cho học tập, chưa phải file DMN hoặc cấu hình đã chạy trên một hệ thống thực tế.

## 1. Phân biệt lớp mô hình, dạng biểu thức và kiểu kết quả

Ba câu hỏi cần tách:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Mô hình yêu cầu quyết định | Decision cần thông tin, logic hoặc căn cứ nào? | Cấp yêu cầu phụ thuộc tiền và điều kiện chứng từ |
| Logic của decision/BKM | Dùng dạng biểu thức nào để tạo kết quả? | Literal expression, context, bảng quyết định hoặc invocation |
| Kiểu của giá trị trả về | Kết quả là số, chuỗi, Boolean, context hay danh sách? | Một chuỗi cấp hoặc context gồm trạng thái và cấp |

Một literal expression có thể tạo số, Boolean, chuỗi hoặc giá trị có cấu trúc; tên “literal expression” không có nghĩa chỉ được chứa một hằng số. Một bảng quyết định cũng không mặc định trả Boolean: nó có thể trả một cấp hoặc kết quả khác theo hợp đồng.

DMN cho phép kết hợp các boxed expression thành cấu trúc lớn hơn, gồm cả những ô chứa biểu thức văn bản. Việc chọn dạng phải giữ đúng nghĩa và phạm vi của logic. [OMG DMN, phần boxed expressions](https://www.omg.org/spec/DMN/1.5/PDF#page=95).

Không suy từ hình thức bảng rằng công việc được thực hiện tuần tự từng dòng như một process. Quan hệ phụ thuộc trong DMN và thứ tự hành động trong BPMN có vai trò khác nhau.

## 2. Khi nào nên giữ một literal expression?

Literal expression phù hợp khi người đọc có thể hiểu và kiểm chứng logic bằng một biểu thức đủ rõ, chẳng hạn:

```feel
amountVnd > 0
```

Đây là một phép kiểm, nhưng riêng nó chưa đủ điều kiện tiền của tình huống vì chưa kiểm tra số nguyên.

```feel
amountVnd > 0 and floor(amountVnd) = amountVnd
```

Biểu thức thứ hai kiểm tra nguyên dương khi đầu vào đã là số. Nó có thể được đặt trong một ô literal expression kèm kiểu kết quả Boolean và mô tả miền đầu vào.

Một phép tính ngắn khác:

```feel
(startedAt - assignedAt) / duration("PT1M")
```

Nó trả số phút khi hai mốc đã đúng kiểu, cùng cơ sở thời gian, đúng lần phân công và đã có mốc bắt đầu. Một ô ngắn vẫn cần hợp đồng, không tự xác minh dữ liệu nguồn.

Giữ literal expression khi:

- Logic có một mục đích dễ nhận biết.
- Điều kiện và các nhánh không bị giấu trong nhiều lớp lồng nhau.
- Đầu vào/đầu ra, đơn vị và miền áp dụng được mô tả rõ.
- Ca kiểm chứng có thể chỉ ra điều kiện nào gây ra kết quả.

Không có giới hạn số ký tự chung để quyết định phải tách. Nếu chuyên gia không tìm được mốc 20 triệu hoặc trạng thái thiếu chứng từ trong một đoạn biểu thức, cần xem lại cách cấu trúc, không chỉ thu nhỏ chữ.

## 3. Chọn dạng biểu thức theo công việc của logic

| Dạng | Khi có ích trong thiết kế | Ví dụ dùng trong bài |
|---|---|---|
| Literal expression | Tính hoặc kiểm một quan hệ ngắn | Kiểm tiền nguyên dương; tính số phút |
| Boxed context | Đặt tên các giá trị trung gian, tạo kết quả có cấu trúc hoặc một kết quả cuối | Giữ kết quả kiểm tiền, đánh giá và dữ liệu báo cáo |
| Decision table | So các tổ hợp điều kiện/kết quả, kiểm biên và chồng lấn | Hai nhánh dưới/từ 20 triệu |
| Boxed function | Định nghĩa logic có tham số để gọi | Hàm chọn cấp theo tiền trong miền phù hợp |
| Boxed invocation | Thể hiện ánh xạ đối số vào logic được gọi | Truyền tiền của lượt vào tham số của hàm/BKM |
| Boxed list | Trình bày một danh sách giá trị/biểu thức | Bộ mã hoặc giá trị mẫu có mục đích rõ |
| Relation | Trình bày danh sách các bản ghi cùng cấu trúc | Các ca đầu vào và đầu ra mong đợi |
| Conditional/filter/iterator dạng boxed nếu công cụ hỗ trợ | Làm rõ rẽ nhánh, chọn phần tử hoặc tạo kết quả cho từng phần tử | Chỉ gọi logic cấp ở nhánh đủ điều kiện; lọc nhóm báo cáo |

Đây là hướng lựa chọn thực hành, không yêu cầu một mô hình phải chứa đủ mọi dạng. Các ô nhỏ có thể tiếp tục là literal expression dù phần bao ngoài là context hoặc bảng.

Ví dụ bộ ba mốc 19.999.999/20.000.000/20.000.001 có thể trình bày dưới dạng relation để đọc các ca. Nó không tự trở thành decision table: mỗi dòng ca là một bản ghi dữ liệu, chưa phải điều kiện khớp quy tắc.

Không đổi kiểu kết quả chỉ để dùng một dạng hiển thị yêu thích. Nếu bên nhận cần một chuỗi cấp nhưng context trả toàn bộ các giá trị trung gian, cần xác định rõ phần kết quả cuối hoặc sửa hợp đồng nơi nhận.

## 4. Căn cứ và miền của ví dụ phân luồng

Quy tắc giả lập được cung cấp:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ, đủ chứng từ dưới 20.000.000 đồng tới trưởng bộ phận; từ 20.000.000 đồng tới giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay, người dùng cụ thể hoặc tiêu chí chấp thuận cuối cùng. Không thêm những nội dung đó khi chuyển logic từ dạng chữ sang các hộp.

Đầu vào minh họa:

| Biến/khái niệm | Nghĩa và điều kiện |
|---|---|
| `amountVnd` | Giá trị tiền của lượt, đơn vị đồng, đúng phiên bản được áp dụng |
| `documentStatus` | COMPLETE: đã xác minh đủ; MISSING: đã xác minh thiếu; UNVERIFIED: chưa đủ căn cứ |
| `requiredLevel` | Cấp yêu cầu, chỉ có sau điều kiện tiền và chứng từ đạt |
| `actualLevel` | Cấp thực tế từ thực thi, không được thay bằng đáp án mong đợi |

Các mã chuỗi là quy ước minh họa. Kết quả chọn cấp không có nghĩa đã phân công một tài khoản, đã có quyền thao tác hoặc đã chấp thuận phiếu.

Nếu tiền là chuỗi chưa đọc được, null hoặc sai kiểu, cần hợp đồng xử lý phù hợp. Điều chắc chắn là không được biến nó thành tiền hợp lệ/cấp mặc định. Bài chưa quy định cách thông báo, trả hay giữ trong các trường hợp đó.

## 5. Tách phép kiểm tiền thành một ô ngắn

Một literal expression minh họa có kiểm kiểu:

```feel
if amountVnd instance of number
then amountVnd > 0 and floor(amountVnd) = amountVnd
else false
```

Đầu ra Boolean dùng cho câu hỏi tiền có đạt điều kiện không. Với số 0, -1 hoặc 1.5, kết quả false. Với 19999999, 20000000 hoặc giá trị số 20000000.0, kết quả true.

False trong biểu thức này có thể do sai kiểu, thiếu giá trị hoặc số không đạt. Nếu cần giải thích, giữ lý do ở kiểm tra dữ liệu/kết quả bao thay vì suy false luôn là tiền 0. Không lấy `floor(amountVnd)` làm số tiền thay thế để cho phần lẻ đi tiếp.

Một cách mô tả trong boxed context, đây là bảng bố cục minh họa:

| Tên mục | Loại ô/nội dung |
|---|---|
| `amountValid` | Literal expression kiểm tiền ở trên |
| `assessment` | Biểu thức điều kiện xét chứng từ, chỉ gọi cấp khi đủ |
| Ô kết quả cuối không đặt tên | Giá trị của `assessment` |

Tên các mục phải có nghĩa và không trùng trong cùng phạm vi. Context có thể giúp đọc các bước tính, nhưng các tên đó không tự là biến quy trình đã được lưu.

## 6. Dùng bảng quyết định cho phần ngưỡng dễ đối chiếu

Miền áp dụng: số tiền đã nguyên dương, chứng từ đã xác minh đủ. Bảng chọn cấp dùng Unique vì hai miền ngưỡng không chồng lấn:

| U | Tiền, đơn vị đồng | Cấp yêu cầu |
|---:|---|---|
| 1 | `<20000000` | `"HEAD"` |
| 2 | `>=20000000` | `"DIRECTOR"` |

Bảng Markdown là bản đọc logic, chưa phải file DMN thực thi. Khi đưa vào công cụ, cần biểu thức đầu vào, kiểu, miền, hit policy và phiên bản được kiểm chứng.

Nhờ bảng, chuyên gia có thể nhìn mốc 20 triệu và phát hiện việc đổi `<` thành `<=`. Nếu chỉ có hai nhánh ngắn, literal expression `if ... then ... else ...` cũng có thể phù hợp. Lựa chọn hình thức không làm một cách đúng hơn nếu nghĩa và hợp đồng tương đương.

Không gọi bảng cho phiếu 25 triệu MISSING để tính sẵn DIRECTOR. Không đưa số tiền 0 vào dòng dưới ngưỡng như phiếu hợp lệ. Miền áp dụng là một phần thiết kế, không phải chú thích tùy ý bỏ đi khi tái sử dụng.

## 7. Kết hợp function và invocation khi dùng lại phần ngưỡng

Nếu cần dùng logic ngưỡng như một thành phần tái sử dụng, có thể định nghĩa hàm/BKM với tham số `eligibleAmount`. Trong miền được phép:

```feel
function(eligibleAmount)
  if eligibleAmount < 20000000
  then "HEAD"
  else "DIRECTOR"
```

Thân hàm có thể được trình bày bằng bảng Unique phía trên thay cho một ô chữ. Hai cách cần cùng tham số, miền và kiểu kết quả. Hàm không có tham số chứng từ nên không tự xác minh hồ sơ; điểm gọi phải bảo vệ điều kiện.

Một bố cục invocation minh họa:

| Nội dung | Giá trị/biểu thức gắn vào |
|---|---|
| Logic được gọi | `selectEligibleLevel` |
| Tham số `eligibleAmount` | `amountVnd` của lượt, đúng phiên bản |

Lời gọi FEEL tương ứng:

```feel
selectEligibleLevel(eligibleAmount: amountVnd)
```

Invocation làm rõ ánh xạ tham số; function định nghĩa logic, còn decision tạo kết luận trong một ngữ cảnh. Chỉ vẽ đường phụ thuộc tới BKM chưa thay ánh xạ lời gọi. [OMG DMN, boxed invocation](https://www.omg.org/spec/DMN/1.5/PDF#page=97).

Không cho nơi gọi tùy đổi ngưỡng 20 triệu bằng một tham số không được quản lý rồi coi vẫn cùng quy tắc. Tham số hóa kỹ thuật không tạo quyền thay đổi chính sách.

## 8. Dùng conditional để bảo vệ nhánh gọi

Một bố cục điều kiện có thể là:

| Nhánh | Loại biểu thức/nội dung |
|---|---|
| if | Điều kiện tiền đạt và chứng từ đủ trong ngữ cảnh đã được tổ chức đúng |
| then | Invocation gọi logic cấp |
| else | Kết quả chưa chọn cấp, phân biệt lý do cần xử lý theo căn cứ |

Bảng trên chỉ giới thiệu cách lồng invocation vào nhánh phù hợp, chưa đủ chi tiết cho toàn bộ xử lý. Với bài, thứ tự đánh giá nghĩa cần rõ hơn một phép AND chung: kiểm tiền trước; nếu hợp lệ mới đi tới chứng từ; nếu thiếu trả trước chọn cấp.

Nếu dùng boxed conditional, điều kiện phải là Boolean theo hợp đồng. Không biến trạng thái null/chưa xác minh thành false rồi mặc nhiên kết luận thiếu. Cần kiểm kiểu, mã và ý nghĩa riêng.

Quan trọng hơn, việc biểu thức bảo vệ lời gọi không chứng minh hệ thống bên ngoài chưa thực hiện công việc chứng từ sớm. Thứ tự công việc vẫn phải được bảo đảm bởi process/cách gọi tương ứng. Lồng các hộp là tổ chức logic, không thay BPMN.

## 9. Một bản FEEL văn bản để đọc toàn bộ cách kết hợp

Ví dụ sau tự khai báo hàm ngưỡng trong cùng context để có thể đọc độc lập. Nếu đưa vào mô hình boxed, có thể tách nó thành function/BKM, thay lời gọi ở nhánh đủ bằng invocation và giữ các mục trong context. Đó là lựa chọn mô hình hóa, không phải tự động chuyển mã sang hình.

```feel
{
  amountValid:
    if amountVnd instance of number
    then amountVnd > 0 and floor(amountVnd) = amountVnd
    else false,

  selectEligibleLevel: function(eligibleAmount)
    if eligibleAmount < 20000000
    then "HEAD"
    else "DIRECTOR",

  assessment:
    if not(amountValid)
    then {
      evaluationStatus: "INVALID_AMOUNT",
      requiredLevel: null
    }
    else if documentStatus = "MISSING"
    then {
      evaluationStatus: "RETURN_SUPPLEMENT",
      requiredLevel: null
    }
    else if documentStatus = "UNVERIFIED"
    then {
      evaluationStatus: "DOCS_UNVERIFIED",
      requiredLevel: null
    }
    else if documentStatus = "COMPLETE"
    then {
      evaluationStatus: "LEVEL_DETERMINED",
      requiredLevel: selectEligibleLevel(
        eligibleAmount: amountVnd
      )
    }
    else {
      evaluationStatus: "DOC_STATUS_NOT_RECOGNIZED",
      requiredLevel: null
    }
}.assessment
```

`amountVnd` và `documentStatus` là đầu vào được cung cấp theo hợp đồng ví dụ. Kết quả cuối lấy thuộc tính `assessment`. Tên assessment không có tính đặc biệt trong FEEL; nếu bỏ phần chọn cuối, biểu thức trả context bao gồm cả các mục khác.

Mã RETURN_SUPPLEMENT là kết luận cần trả bổ sung, chưa chứng minh tác vụ gửi đã hoàn thành. INVALID_AMOUNT chưa quy định từ chối vĩnh viễn. DOCS_UNVERIFIED khác MISSING và chưa có hành vi xử lý cuối được cung cấp. Các mã chẩn đoán này là thiết kế minh họa, không phải cấp thứ ba.

Hàm ngưỡng được khai báo nhưng chỉ được gọi trong nhánh COMPLETE sau tiền đạt ở ví dụ. Không di chuyển lời gọi ra một mục được tính cho mọi lượt chỉ để context trông đối xứng: việc đó có thể tạo cấp trước khi đủ điều kiện, trái quy tắc của bài.

## 10. Kết quả cuối của context cần được xác định rõ

Boxed context có các mục mang tên và có thể có ô kết quả cuối. Không có ô kết quả cuối thì các mục cùng tạo giá trị context; có ô kết quả cuối thì giá trị được lấy từ biểu thức ở ô đó. [Mô tả context trong logic DMN](https://docs.redhat.com/en/documentation/red_hat_process_automation_manager/7.8/html/designing_a_decision_service_using_dmn_models/dmn-con_dmn-models).

Ba trường hợp cần phân biệt:

| Thiết kế | Ý nghĩa kết quả |
|---|---|
| Có một mục được đặt tên `result` | `result` chỉ là tên một thuộc tính thông thường |
| Chọn `.result` từ context văn bản | Lấy giá trị thuộc tính đó, khi nó đã được tạo đúng |
| Ô result cuối không đặt tên trong boxed context | Xác định giá trị trả về của context theo bố cục đó |

Không tạo một mục tên `result` rồi mặc nhiên cho rằng bên nhận chỉ nhận mục đó. Cũng không đổi từ trả chuỗi cấp sang trả cả context mà bỏ cập nhật hợp đồng nơi gọi.

Khi mục trung gian đã có, các mục sử dụng phải tham chiếu đúng phạm vi. Tránh đặt tên giống nhau cho dữ liệu ngoài và mục cục bộ khiến người đọc không biết đang dùng giá trị nào. Tên/ngữ cảnh thay đổi có thể làm một biểu thức ngắn không còn cùng nghĩa.

## 11. Relation và list để trình bày dữ liệu, không thay quy tắc

Một relation minh họa cho các ca đủ điều kiện:

| `exampleId` | `amountVnd` | `documentStatus` | `expectedLevel` |
|---|---:|---|---|
| `"EX1"` | 19999999 | `"COMPLETE"` | `"HEAD"` |
| `"EX2"` | 20000000 | `"COMPLETE"` | `"DIRECTOR"` |
| `"EX3"` | 20000001 | `"COMPLETE"` | `"DIRECTOR"` |

Ở đây mỗi hàng là một bản ghi ví dụ. Không có hit policy, không có ô điều kiện như `<20000000` và không tự đánh giá cấp cho một đầu vào mới. Muốn dùng để kiểm chứng, cần lời gọi logic trên từng ca rồi so expected với actual theo thiết kế.

Một boxed list có thể chứa các mã hoặc kết quả mẫu khi danh sách là điều cần trả. Không dùng vị trí đầu/cuối như ưu tiên nghiệp vụ nếu chưa có căn cứ. Khi lọc/tạo danh sách bằng biểu thức, giữ khóa và dữ liệu thiếu cần báo riêng.

Tách dữ liệu ca và logic giúp tránh viết một dòng quy tắc cố định cho từng phiếu thực tế. Số lượng phiếu thay đổi không nên làm bảng ngưỡng phải sinh thêm hàng cho mỗi giao dịch.

## 12. Kết hợp context và literal expression cho phép đo

Định nghĩa chờ của bài:

> Chờ hoàn tất sau phân công = lúc người nhận cùng lần đầu bắt đầu − lúc phân công lần đầu.

Tuổi chờ mở dùng mốc chốt trừ lúc phân công khi được xác nhận chưa bắt đầu. Không có mốc bắt đầu mà chưa rõ nguồn thì chưa được coi chắc chắn còn mở.

Giả định các danh sách đầu vào đã được xác minh:

- `completedWaitMinutes`: các số phút chờ đã hoàn tất trong nhóm cần đo.
- `openWaits`: danh sách context gồm mã lượt và tuổi chờ đã xác nhận ở mốc chốt.
- `unknownWaitCount`: số lượt chưa đủ dữ liệu để kết luận chờ.

Một context tổng hợp:

```feel
{
  completedCount: count(completedWaitMinutes),
  completedMean:
    if completedCount = 0
    then null
    else mean(completedWaitMinutes),
  openCount: count(openWaits),
  openCases: openWaits,
  unresolvedCount: unknownWaitCount
}
```

Các mục count/mean là literal expression nhỏ; dữ liệu và kết quả bao là context. Có thể dùng boxed filter/iterator để chuẩn bị các nhóm trong công cụ hỗ trợ, nhưng phải giữ điều kiện và đơn vị tương đương. Không lọc mất nhóm chưa rõ rồi coi dữ liệu đầy đủ.

Không có chờ hoàn tất thì trung bình null trong hợp đồng này, không phải 0 phút. Không cần thêm timer chỉ để đo; hành vi nhắc/hết hạn cần quy tắc riêng. Chưa có SLA trong bài để kết luận một tuổi chờ cụ thể vi phạm thời hạn.

## 13. Ví dụ độc lập về tổng hợp và định danh

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn riêng 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Giả định hai yêu cầu duy nhất đã thực hiện thành công và không có giao dịch khác.

Một literal expression `900000 - (300000 + 200000)` trả 400000 đồng. Có thể đặt trong context với các mục tổng hoàn và giá trị còn lại để giải thích. Nhưng nếu tập đầu vào chứa cả bản gửi lại như khoản thứ ba, đổi từ chữ sang hộp không sửa được tổng sai 700000 đồng. Tập nghiệp vụ đúng có tổng hoàn 500000 đồng, còn 400000 đồng.

Cần phân biệt mã đơn hàng, mã yêu cầu hoàn, event vòng đời và lần nhận. Không khử trùng theo số tiền hoặc mã đơn hàng đơn độc, không xóa mọi event cùng yêu cầu; cùng khóa khác nội dung cần đối soát. Đây là điều kiện dữ liệu trước phép tổng hợp, không tự là chức năng của một boxed context hoặc Collect.

Ví dụ độc lập API giao hàng có sự kiện đến sai thứ tự, gửi trùng hoặc thất lạc, đối soát theo mã vận đơn + mã sự kiện. Cùng cặp khóa khác nội dung cần đối soát; khác vận đơn không gộp chỉ vì cùng mã event. Thứ tự nhận và số trong mã không tự là thứ tự nghiệp vụ, thiếu bản tin chưa chứng minh công việc không xảy ra.

Các ngữ cảnh này không cộng vào mẫu số phiếu. Chúng cho thấy hình thức biểu thức không thay thế hợp đồng dữ liệu và nguồn bằng chứng.

## 14. Bài thực hành phần A: chọn và kết hợp dạng biểu thức

### Đề bài

Dùng căn cứ và ví dụ trong bài. Hãy:

1. Phân biệt literal expression với literal value và giải thích vì sao chúng không đồng nghĩa.
2. Chọn dạng cho kiểm tiền, bảng ngưỡng, logic tái sử dụng, ánh xạ đối số, dữ liệu ca và báo cáo có nhiều mục.
3. Thiết kế một boxed context bằng bảng minh họa, trong đó mỗi mục có tên, loại biểu thức và kiểu kết quả.
4. Chỉ ra nhánh nào được gọi logic cấp; nêu vì sao không tính sẵn cho lượt 25 triệu MISSING.
5. So kết quả trả cả context với chỉ trả assessment; chỉ ra nơi gọi nào cần cập nhật khi đổi kiểu đầu ra.
6. Giải thích vì sao relation các ca không thay bảng ngưỡng và vì sao mũi tên DRD không thay thứ tự BPMN.
7. Viết ca cho 0, 1.5, 19999999 COMPLETE, 20000000 COMPLETE, 25000000 MISSING và UNVERIFIED.
8. Nêu điều phải kiểm khi chuyển từ bản FEEL chữ sang dạng hộp trong công cụ.

### Gợi ý tự đối chiếu

Literal value là một giá trị như số/chuỗi; literal expression có thể chứa tính toán, điều kiện hoặc lời gọi. Nó là một dạng boxed expression, không phải nhóm đối lập. Kiểm tiền có thể là ô FEEL; ngưỡng có thể là bảng U; logic dùng lại là function/BKM; ánh xạ là invocation; dữ liệu ca là relation/list; nhiều mục có tên là context.

Kết quả context cần hợp đồng rõ: `.assessment` chọn thuộc tính cụ thể trong ví dụ, còn một mục tên result không tự biến thành ô kết quả cuối của boxed context. Đổi đầu ra làm nơi tiêu thụ phải xem lại.

0/1.5 không đi tới chọn cấp. 19999999 COMPLETE cho HEAD; đúng 20000000 COMPLETE cho DIRECTOR. 25000000 MISSING kết luận bổ sung trước chọn cấp, không tạo cấp sẵn. UNVERIFIED chưa đủ căn cứ; danh mục/chính sách xử lý đầy đủ còn thiếu. Kết luận chưa tự thực hiện việc trả/phân công/duyệt.

Khi chuyển hình thức, giữ tên/phạm vi, kiểu, đơn vị, miền, nhánh gọi, tham số và output; kiểm chứng ca biên/ngoài miền cùng phiên bản thực thi. Không coi mô hình hộp là tương đương chỉ vì có cùng tên.

## 15. Bài thực hành phần B: kết hợp quyết định và đối soát thực tế

### Đề bài

Tập giả lập có bảy lượt khác nhau. Số tiền là giá trị số, đơn vị đồng. Các mốc cùng ngày, cùng múi giờ; mốc chốt 10:00. Tiền/chứng từ và cấp đầu tiên đủ căn cứ đối chiếu trong phạm vi; riêng trạng thái bắt đầu X07 chưa đủ nguồn xác minh. Dấu “—” không phải 0.

| Lượt | Tiền | Chứng từ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| X01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| X02 | 20.000.000 | Đủ; sau sai cấp có chuyển lại | Trưởng bộ phận | 09:05 | 09:25 |
| X03 | 0 | Dừng trước chứng từ/chọn cấp | Chưa chọn | — | — |
| X04 | 25.000.000 | Thiếu; trả trước chọn cấp | Chưa chọn | — | — |
| X05 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| X06 | 18.000.000 | Đủ; xác nhận chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:20 | Chưa bắt đầu, đã xác nhận |
| X07 | 19.000.000 | Đủ; nguồn mốc bắt đầu thiếu | Trưởng bộ phận | 09:30 | Chưa rõ |

Không có mốc đúng cấp bắt đầu sau chuyển lại X02. Bảng chưa cho biết ai đã duyệt cuối cùng.

Thực hiện:

- Dùng kết quả mong đợi của mô hình cho từng lượt, giữ miền gọi bảng cấp.
- Tính sai cấp lần đầu với mẫu số lượt hợp lệ, đủ chứng từ có phân công đầu tiên đã xác minh.
- Tạo context báo cáo gồm số đã bắt đầu, trung bình chờ hoàn tất, các lượt mở với tuổi chờ và số chưa rõ.
- Phân biệt dữ liệu kết quả mô hình với dữ liệu thực tế cần cho chỉ số.
- Nêu vì sao sửa mô hình đúng không làm lịch sử X02 đúng và không tạo mốc bắt đầu cho X06/X07.

### Gợi ý tự đối chiếu

X01/X02/X05/X06/X07 đủ điều kiện gọi bảng, cấp mong đợi lần lượt HEAD, DIRECTOR, DIRECTOR, HEAD, HEAD. X03 không đạt tiền; X04 thiếu phải trả trước chọn cấp. Không tạo DIRECTOR trước cho X04.

X02 sai trên năm lượt đủ điều kiện có phân công đầu tiên, tỷ lệ 1/5 = 20%. X07 đủ dữ liệu đối chiếu cấp dù chưa đủ về chờ, nên thuộc mẫu số cấp. X03/X04 không thuộc mẫu số này. Sửa sau không xóa sai lần đầu của tập lịch sử.

Có ba chờ hoàn tất 10,20,30 phút, trung bình 20 phút. Một lượt mở đã xác nhận X06 có tuổi chờ 40 phút. Một lượt X07 chưa đủ dữ liệu chờ, không tự coi đang chờ 30 phút hoặc điền 0. Context có thể giữ `completedCount: 3`, `completedMean: 20`, danh sách X06/40 và `unresolvedCount: 1` theo hợp đồng đã nêu.

Cấp yêu cầu đến từ mô hình; cấp thực tế, lịch sử và mốc đến từ thực thi. Chưa có SLA để kết luận 40 phút vi phạm, chưa có mốc đúng cấp bắt đầu sau chuyển X02 hoặc dữ liệu phê duyệt cuối để trả lời thêm. Thay cách biểu diễn logic không tạo các sự kiện thực tế còn thiếu.

## 16. Giữ mô hình vừa đủ rõ để tiếp tục sử dụng

Một cách kết hợp phù hợp cần giúp người khác:

- Đọc được câu hỏi và kết quả của decision.
- Tìm được literal expression ở những phép kiểm/tính ngắn.
- Theo dõi các mục trung gian và giá trị trả cuối của context.
- Đối chiếu điều kiện/kết quả của bảng và miền được gọi.
- Hiểu function định nghĩa gì, invocation truyền gì và căn cứ nào áp dụng.
- Phân biệt relation/list dữ liệu với quy tắc và thứ tự công việc.
- Kiểm chứng ca biên, ngoài miền, dữ liệu chưa xác minh và kết quả đang mở.

Các dạng boxed expression được công cụ hỗ trợ tới đâu phải được xác minh theo phiên bản lựa chọn. Bài trình bày cách thiết kế và đọc logic, chưa tuyên bố đã tạo một file DMN thực thi hoặc kiểm chứng trên engine cụ thể.

Kết hợp literal expression với các dạng hộp khác là làm cho cùng một ý nghĩa dễ đọc và kiểm chứng hơn. Chọn dạng theo mục đích, giữ hợp đồng và điểm gọi rõ giúp BA tránh cả đoạn chữ quá rối lẫn mô hình nhiều hộp nhưng mất điều kiện nghiệp vụ.