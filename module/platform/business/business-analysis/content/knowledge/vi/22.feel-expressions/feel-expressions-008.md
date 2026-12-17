# Định nghĩa hàm và tái sử dụng logic nghiệp vụ

Một điều kiện xuất hiện ở nhiều quyết định rất dễ bị sao chép rồi thay đổi không đồng nhất. Chỗ này kiểm tra tiền dương, chỗ khác kiểm tra nguyên dương; chỗ này dùng dưới 20 triệu, chỗ khác dùng không quá 20 triệu. Hàm FEEL giúp đóng gói một phần logic có đầu vào và kết quả rõ để sử dụng lại mà không chép toàn bộ biểu thức.

Tái sử dụng có ích khi các nơi gọi thật sự cần cùng một ý nghĩa nghiệp vụ. Một hàm tổng quát nhưng bỏ mất điều kiện trước, giấu ngưỡng trong biến bên ngoài hoặc trả kết quả không rõ nghĩa có thể làm sai lệch lan rộng hơn. BA cần thiết kế hợp đồng, phạm vi và phiên bản của logic cùng với cách gọi.

Bài học dùng quy trình phân luồng phiếu giả lập. Tên hàm, mã kết quả và cấu trúc context được thêm để minh họa. Các biểu thức chưa được xác nhận chạy trên một engine cụ thể và không phải chức năng hoặc chính sách có sẵn của tổ chức thực tế.

## 1. Hàm tạo giá trị từ các đối số

Dạng định nghĩa cơ bản:

```feel
function(a, b) a + b
```

`a`, `b` là tham số; `a + b` là thân hàm. Khi gọi, các đối số được gắn với tham số rồi biểu thức thân tạo kết quả. Có thể dùng tên trong context để giữ và gọi hàm:

```feel
{
  addValues: function(a, b) a + b,
  example: addValues(3, 4)
}.example
```

Kết quả của ví dụ là 7. Phần định nghĩa hàm tự nó là một giá trị hàm, chưa phải tổng 7 cho đến khi được gọi với các đối số.

FEEL hỗ trợ gọi theo vị trí hoặc theo tên đối số. Với tên, phải dùng đúng tên tham số trong hợp đồng. [Hàm do người dùng định nghĩa và lời gọi FEEL](https://docs.camunda.io/docs/components/modeler/feel/language-guide/feel-functions/).

```feel
{
  addValues: function(a, b) a + b,
  byPosition: addValues(3, 4),
  byName: addValues(b: 4, a: 3)
}
```

Hai kết quả số trong context đều là 7. Với lời gọi theo vị trí, thứ tự quan trọng. Với lời gọi theo tên, vị trí có thể khác nhưng tên và nghĩa phải khớp.

Không thêm câu lệnh `return` kiểu lập trình mệnh lệnh trước thân hàm. Thân là biểu thức; nếu cần nhiều bước tính, có thể dùng context rồi chọn kết quả cần trả. FEEL `for ... return ...` là một cấu trúc biểu thức khác, không phải lệnh thoát hàm.

## 2. Chỉ đóng gói logic có hợp đồng đủ rõ

Một hợp đồng hàm nên mô tả:

| Thành phần | Câu hỏi |
|---|---|
| Tên/mục đích | Hàm trả lời câu hỏi nào? |
| Tham số | Tên, nghĩa, kiểu, đơn vị và phiên bản dữ liệu cần dùng? |
| Miền áp dụng | Điều kiện nào được hàm kiểm, điều kiện nào do bên gọi bảo đảm? |
| Kết quả | Kiểu, tập giá trị và nghĩa của từng kết quả? |
| Không đủ dữ liệu | Sai kiểu, thiếu, chưa xác minh hoặc ngoài miền được biểu diễn thế nào? |
| Căn cứ | Quy tắc và nguồn nào quyết định logic? |
| Nơi sử dụng | Decision, BKM hoặc biểu thức nào sẽ gọi? |
| Kiểm chứng | Ca bình thường, biên và ngoài miền nào cần giữ? |
| Phiên bản | Thay đổi gì làm các nơi gọi phải xem lại? |

Một hàm tên `process` có thể quá rộng. `isPositiveIntegerAmount` rõ là kiểm tra điều kiện giá trị. `requiredApprovalLevel` rõ là kết luận cấp, chưa phải thực hiện phân công hoặc chấp thuận cuối cùng.

Không dùng chung một hàm chỉ vì hai nơi đều có câu `x > 0`. Tiền nguyên dương, số lượng hàng hoặc thời gian chờ có thể có miền và đơn vị khác nhau. Chờ 0 phút có thể hợp lệ, trong khi tiền 0 không đạt điều kiện của bài.

## 3. Căn cứ nghiệp vụ cho các hàm minh họa

Quy tắc giả lập được cung cấp:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ, đủ chứng từ dưới 20.000.000 đồng tới trưởng bộ phận; từ 20.000.000 đồng tới giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay, người dùng cụ thể hoặc tiêu chí chấp thuận cuối cùng. Hàm không được tự sinh những chính sách đó.

Hai kết quả cấp minh họa là `"HEAD"` cho trưởng bộ phận và `"DIRECTOR"` cho giám đốc. Trạng thái chứng từ minh họa gồm `"COMPLETE"`, `"MISSING"`, `"UNVERIFIED"`. Các mã này cần được ánh xạ với thuật ngữ, không phải nhãn hệ thống có sẵn.

Phạm vi bài tập là tính điều kiện/kết quả để hỗ trợ quy trình. Gọi hàm không tự gửi yêu cầu bổ sung, tạo phân công, cấp quyền hay thực hiện phê duyệt.

## 4. Hàm kiểm tra số nguyên dương

Một ví dụ định nghĩa và sử dụng:

```feel
{
  isPositiveIntegerAmount: function(value)
    if value instance of number
    then value > 0 and floor(value) = value
    else false,
  result: isPositiveIntegerAmount(20000000)
}.result
```

Kết quả mong đợi true. Hàm kiểm tra kiểu số trước khi đánh giá điều kiện dương/nguyên. `floor(value) = value` kiểm giá trị không có phần lẻ; không dùng `floor` làm giá trị thay thế để hợp thức hóa tiền không nguyên.

| Đối số | Kết quả Boolean mong đợi | Điều cần hiểu |
|---|---|---|
| `1` | true | Nguyên và dương |
| `20000000` | true | Nguyên và dương |
| `20000000.0` | true | Giá trị vẫn nguyên, dù cách hiển thị có `.0` |
| `0` | false | Không dương |
| `-1` | false | Không dương |
| `1.5` | false | Dương nhưng không nguyên |
| `"20000000"` | false | Chuỗi, chưa là giá trị số theo hợp đồng này |
| `null` được cung cấp | false | Chưa có giá trị số để đạt điều kiện |

Cách dùng kiểu, toán tử và kiểm tra `instance of` cần được đọc đúng với FEEL. [Biểu thức Boolean và kiểm tra kiểu](https://docs.camunda.io/docs/components/modeler/feel/language-guide/feel-boolean-expressions/).

Boolean false gộp nhiều lý do trong hợp đồng hàm này. Nếu cần phản hồi/đối soát, phải giữ lý do như sai kiểu, thiếu giá trị, không dương hoặc không nguyên ở lớp phù hợp. Không suy false luôn nghĩa người gửi đã nhập số 0.

Bài chưa có quy tắc đọc chuỗi `"20 triệu"`, dấu phân nhóm hoặc đơn vị khác. Hàm không tự chuyển đổi. Cần quy ước riêng nếu muốn chấp nhận các biểu diễn đó; không dùng kết quả false để tự từ chối phiếu vĩnh viễn.

## 5. Tách logic cấp và điều kiện sử dụng

Có thể có hàm nhỏ nhận tiền đã đủ điều kiện giá trị:

```feel
function(amountVnd)
  if amountVnd < 20000000
  then "HEAD"
  else "DIRECTOR"
```

Hàm này không tự kiểm tra chứng từ hoặc biết phiếu nào. Nếu gọi với tiền 0, nó có thể trả HEAD theo biểu thức, nhưng đó không phải kết quả được phép dùng trong bài. Vì vậy cần hợp đồng miền rõ và một điểm gọi bảo vệ điều kiện.

Một cách thêm bảo vệ giá trị là:

```feel
{
  isPositiveIntegerAmount: function(value)
    if value instance of number
    then value > 0 and floor(value) = value
    else false,
  levelForValidAmount: function(amountVnd)
    if isPositiveIntegerAmount(amountVnd)
    then
      if amountVnd < 20000000
      then "HEAD"
      else "DIRECTOR"
    else null,
  example: levelForValidAmount(20000000)
}.example
```

Kết quả DIRECTOR. Việc gọi hàm kiểm tra trước đã bảo vệ điều kiện tiền, nhưng `levelForValidAmount` vẫn chưa biết chứng từ. Không gọi nó để tính sẵn cấp cho phiếu 25 triệu thiếu hồ sơ. Điều kiện tiền đủ chưa đồng nghĩa điều kiện nghiệp vụ đủ để chọn cấp.

Nếu hàm chỉ phục vụ một nơi và logic rất ngắn, có thể đặt trực tiếp trong decision. Tách hàm cần lý do như dùng lại, quản lý hợp đồng hoặc giảm lặp logic có nguy cơ lệch; không phải càng nhiều hàm càng tốt.

## 6. Hàm bao giữ miền và kết quả chẩn đoán

Ví dụ sau đặt các hàm trong một context để có thể đọc và gọi cùng phạm vi. Hàm bao chỉ trả cấp sau tiền hợp lệ và trạng thái COMPLETE:

```feel
{
  isPositiveIntegerAmount: function(value)
    if value instance of number
    then value > 0 and floor(value) = value
    else false,

  levelForValidAmount: function(amountVnd)
    if isPositiveIntegerAmount(amountVnd)
    then
      if amountVnd < 20000000
      then "HEAD"
      else "DIRECTOR"
    else null,

  evaluateSubmission: function(amountVnd, documentStatus)
    if not(isPositiveIntegerAmount(amountVnd))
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
      requiredLevel: levelForValidAmount(amountVnd)
    }
    else {
      evaluationStatus: "DOC_STATUS_NOT_RECOGNIZED",
      requiredLevel: null
    },

  example: evaluateSubmission(
    amountVnd: 25000000,
    documentStatus: "MISSING"
  )
}.example
```

Kết quả mong đợi:

```feel
{
  evaluationStatus: "RETURN_SUPPLEMENT",
  requiredLevel: null
}
```

Các mã là thiết kế phản hồi minh họa để phân biệt lý do. RETURN_SUPPLEMENT là kết luận cần trả bổ sung, không chứng minh thông báo đã được gửi. INVALID_AMOUNT nói không đạt hàm kiểm tiền, chưa quy định cách thông báo/trả/giữ cụ thể. DOCS_UNVERIFIED giữ việc chưa có căn cứ, không biến nó thành thiếu hoặc đủ.

Hàm kiểm tra tiền được sử dụng trước các nhánh chứng từ trong thân hàm bao. Tuy nhiên, nó không chứng minh một công việc kiểm tra chứng từ ở hệ thống bên ngoài đã xảy ra sau tiền. Quy trình/cách gọi cần bảo đảm ràng buộc đó. Đối với lượt tiền sai, không được tổ chức công việc xác minh chứng từ trước rồi dùng hàm này như bằng chứng thứ tự đã đúng.

## 7. Đặc tả cách gọi và kiểu kết quả

| Hàm | Đầu vào | Đầu ra | Điều kiện cần giữ |
|---|---|---|---|
| `isPositiveIntegerAmount` | Giá trị đã cung cấp cho kiểm tra | Boolean | False không tự mô tả lý do chi tiết |
| `levelForValidAmount` | Tiền theo đơn vị đồng | HEAD/DIRECTOR hoặc null khi tiền không đạt | Bên gọi vẫn phải bảo đảm chứng từ đủ trước khi dùng để chọn cấp |
| `evaluateSubmission` | Tiền và mã kết quả chứng từ theo hợp đồng | Context có trạng thái và cấp nếu có | Trạng thái chứng từ phải có nguồn/căn cứ; không tự xác minh danh mục |

Tên tham số là một phần hợp đồng cho lời gọi có tên. Đổi `amountVnd` thành tên khác có thể làm các nơi gọi có tên phải cập nhật, ngay cả khi biểu thức ngưỡng không đổi.

Đổi kết quả từ một chuỗi cấp sang context cũng là thay hợp đồng. Nơi dùng cũ không thể tiếp tục so trực tiếp cả context với `"DIRECTOR"`; cần lấy thuộc tính phù hợp và xử lý trạng thái chưa có cấp.

Không làm mặc định HEAD khi lời gọi trả null hoặc khi tên hàm/đối số không khớp. Theo hành vi được tài liệu công cụ mô tả, những vấn đề gọi hàm có thể không cho một kết quả nghiệp vụ sử dụng được; cần kiểm chứng và đối soát, không coi là cấp thấp hơn. [Hàm FEEL và hành vi khi lời gọi không phù hợp](https://docs.camunda.io/docs/components/modeler/feel/language-guide/feel-functions/).

## 8. Tránh phụ thuộc ẩn và tham số hóa sai chính sách

Một hàm có thể tham chiếu tên trong ngữ cảnh xung quanh. Nếu nó phụ thuộc một biến như `threshold`, người đọc có thể không biết bản ngưỡng nào đang được dùng.

Cần chọn rõ:

- Logic gắn ngưỡng theo phiên bản quy tắc đã được xác nhận; hoặc
- Tham số/ngữ cảnh quy tắc được truyền từ nguồn cấu hình có trách nhiệm và phiên bản rõ.

Không cho mọi bên gọi tùy truyền ngưỡng 15 triệu hoặc 25 triệu rồi coi vẫn cùng quy tắc bài. Tính tổng quát kỹ thuật không tạo quyền thay đổi chính sách. Trong ví dụ, mốc 20 triệu cố định theo căn cứ được cung cấp.

Tương tự, không dùng một hàm âm thầm đọc thời điểm hiện tại khi câu hỏi yêu cầu mốc chốt lịch sử. Truyền `cutoffAt` hoặc mốc cần thiết giúp ca kiểm chứng tái hiện được cùng điều kiện.

Tên hàm giống nhau không chứng minh nghĩa giống nhau. Khi tái sử dụng giữa các miền, cần so đối tượng, đơn vị, trạng thái, nguồn và điều kiện. Không dùng hàm chọn cấp phiếu cho quyết định hoàn tiền chỉ vì cả hai có số tiền.

## 9. Hàm tính chờ với hai mốc rõ ràng

Một ví dụ hàm phục vụ đo, giả định các mốc có cơ sở thời gian nhất quán:

```feel
{
  elapsedMinutes: function(fromAt, toAt)
    if fromAt instance of date and time
    then
      if toAt instance of date and time
      then
        if toAt >= fromAt
        then (toAt - fromAt) / duration("PT1M")
        else null
      else null
    else null,

  example: elapsedMinutes(
    fromAt: date and time("2026-12-15T09:05:00+07:00"),
    toAt: date and time("2026-12-15T09:25:00+07:00")
  )
}.example
```

Kết quả mong đợi 20 phút. Hàm chấp nhận khoảng 0 khi hai mốc bằng nhau; không tái sử dụng ràng buộc nguyên dương của tiền cho thời gian chờ.

Điều kiện kiểu chưa đủ kiểm chứng ý nghĩa. Hai mốc phải cùng lần phân công, đúng thứ tự hành vi và cùng cơ sở thời gian. Hàm không biết `fromAt` có phải lúc phân công hay mốc bất kỳ nào người gọi truyền vào.

Nếu khoảng âm hoặc sai kiểu, null trong ví dụ là dấu hiệu không có kết quả dùng được theo hợp đồng, không phải 0 phút. Lý do cần được giữ ở phần kiểm tra dữ liệu phù hợp. Không lấy trị tuyệt đối để che liên kết/thời gian sai.

Với lượt đã bắt đầu, gọi bằng lúc phân công và lúc người nhận cùng lần bắt đầu. Với lượt được xác nhận còn mở tại chốt, có thể gọi cùng hàm số học bằng lúc phân công và mốc chốt, nhưng phải đặt tên kết quả là tuổi chờ mở. Cùng công thức số học không làm hai chỉ số có cùng ý nghĩa.

Nếu mốc bắt đầu vắng mà chưa biết công việc có bắt đầu hay mất log, không tự dùng mốc chốt. Cần nguồn xác nhận trạng thái trước khi tính tuổi chờ mở.

## 10. Tái sử dụng ở context, BKM và nhiều mô hình

Định nghĩa trong context cho phép sử dụng trong ngữ cảnh đó. Nó không tự cài một hàm toàn cục cho mọi bảng/quy trình.

Khi logic cần quản lý như thành phần quyết định tái sử dụng, có thể xem xét BKM trong DMN với tham số, logic và lời gọi tương ứng. Knowledge requirement biểu diễn quan hệ gọi; logic phần gọi vẫn cần ánh xạ các tham số. [OMG DMN, knowledge requirement](https://www.omg.org/spec/DMN/1.5/PDF#page=30).

Cần giữ:

- Chữ ký tham số và kết quả.
- Miền áp dụng và điều kiện được kiểm ở trong/ngoài.
- Nguồn quy tắc, phiên bản và hiệu lực được xác nhận.
- Những decision/BKM hoặc biểu thức sử dụng.
- Các ca kiểm chứng và bằng chứng phiên bản thực thi.
- Cách phát hành/tham chiếu logic theo khả năng công cụ thực tế.

Không mặc định việc sao chép một đoạn hàm vào ba bảng là đã có một bản dùng chung. Chúng có thể thành ba bản khác nhau khi sửa. Ngược lại, một thành phần dùng chung làm ảnh hưởng rộng hơn khi đổi, nên cần phân tích nơi gọi và kiểm chứng liên quan.

Một BKM hoặc hàm cũng không tự là dịch vụ API. Cách cho quy trình/hệ thống sử dụng, xử lý dữ liệu/ngoại lệ và quyền thao tác cần thiết kế riêng theo phạm vi.

## 11. Kiểm chứng hàm và nơi gọi bằng các ca khác nhau

| Lớp ca | Điều cần chứng minh |
|---|---|
| Hàm kiểm tiền | Số 0/âm/phần lẻ không đạt; nguyên dương đạt; sai kiểu không thành tiền hợp lệ |
| Hàm ngưỡng | Dưới/đúng/trên 20 triệu đúng trong miền sử dụng |
| Hàm bao | Thiếu và chưa xác minh không tạo cấp; trạng thái lạ được phân biệt |
| Lời gọi | Thứ tự/tên đối số, đơn vị và phiên bản được ánh xạ đúng |
| Quy trình | Tiền trước, chứng từ sau khi tiền đạt, trả thiếu trước chọn cấp |
| Hàm thời gian | Hai mốc đúng kiểu, khoảng 0, qua ngày, khoảng âm và dữ liệu thiếu |
| Nơi tiêu thụ | Đọc đúng chuỗi/context, không mặc định cấp khi kết quả không có |

Một hàm ngưỡng đạt các ca riêng chưa chứng minh process gọi đúng miền. Một hàm bao trả kết luận bổ sung cũng chưa chứng minh tác vụ trả đã được thực hiện. Cần tách kết quả logic khỏi hành động thực tế.

Tái sử dụng không loại nhu cầu kiểm chứng ở nơi gọi. Nó giảm số bản logic phải quản lý và giúp tập trung các ca cốt lõi, nhưng đơn vị/nguồn/phiên bản có thể vẫn bị ánh xạ sai tại một nơi sử dụng.

## 12. Ví dụ độc lập: hàm không tự giải quyết định danh nghiệp vụ

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn riêng 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Giả định cả hai yêu cầu duy nhất đã thực hiện thành công và không có giao dịch khác.

Một hàm tổng có thể cộng một danh sách số, nhưng phải nhận đúng tập khoản hoàn. Hai yêu cầu duy nhất tạo tổng 500.000 đồng, còn 400.000 đồng. Nếu đưa ba lần nhận thành ba phần tử 300.000/200.000/200.000, phép tính có thể trả 700.000 mà vẫn đúng số học, sai nghiệp vụ.

Hợp đồng cần phân biệt mã yêu cầu, lần nhận và event vòng đời. Không khử trùng theo số tiền hoặc mã đơn hàng đơn độc; cùng mã yêu cầu khác nội dung cần đối soát. Bài chưa cung cấp điều kiện cho phép hoàn mới hoặc quyền duyệt hoàn.

Ví dụ độc lập khác về API giao hàng: sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc, đối soát theo mã vận đơn + mã sự kiện. Một hàm nhận diện trùng cần đúng hai thành phần khóa và nội dung bất nhất; không tự lấy event cuối nhận làm trạng thái hiện tại. Mã sự kiện không tự là thứ tự thời gian, thiếu event chưa chứng minh hoạt động không xảy ra.

Các tình huống này không dùng cùng hàm cấp phiếu chỉ vì đều có số hoặc mã. Tái sử dụng nên đi theo ý nghĩa được chia sẻ, không chỉ hình dạng dữ liệu.

## 13. Bài thực hành phần A: hợp đồng và hàm

### Đề bài

Dùng các hàm trong bài. Hãy:

1. Viết hợp đồng cho `isPositiveIntegerAmount`, gồm kiểu, miền, kết quả và giới hạn giải thích false.
2. Gọi hàm với 0, -1, 1.5, 20000000.0, chuỗi `"20000000"` và null được cung cấp.
3. Viết lời gọi theo vị trí và theo tên cho `evaluateSubmission` với 20 triệu COMPLETE và 25 triệu MISSING.
4. Chỉ ra vì sao gọi `levelForValidAmount` trước khi biết chứng từ đủ là dùng sai hợp đồng của quy trình.
5. Nêu sự khác nhau giữa RETURN_SUPPLEMENT với thông báo bổ sung đã thực sự gửi.
6. Sửa thiết kế mà mọi nơi gọi được tự truyền một ngưỡng tùy ý; ghi căn cứ/phiên bản cần giữ.
7. Viết ca thời gian cùng lúc, qua ngày và khoảng âm cho `elapsedMinutes`.
8. Nêu điều cần thêm khi đưa hàm context thành thành phần tái sử dụng ở nhiều mô hình.

### Gợi ý tự đối chiếu

Các kết quả kiểm tiền lần lượt false, false, false, true, false, false theo hợp đồng minh họa. False không tự chỉ ra nguyên nhân chi tiết hoặc cách xử lý cuối của phiếu. Không làm tròn 1.5 để cho đi tiếp.

20 triệu COMPLETE cho trạng thái LEVEL_DETERMINED, cấp DIRECTOR. 25 triệu MISSING cho RETURN_SUPPLEMENT và cấp null. Lời gọi có tên dùng đúng `amountVnd`, `documentStatus`; lời gọi theo vị trí giữ đúng thứ tự.

Hàm ngưỡng chỉ tính cấp trong ngữ cảnh đủ điều kiện. Có kết quả ngưỡng chưa chứng minh được phép dùng nó trước chứng từ. Mã kết luận bổ sung khác hành động gửi/nhận. Ngưỡng phải theo căn cứ được xác nhận, không tùy người gọi. Tái sử dụng rộng cần hợp đồng, nguồn/phiên bản, ánh xạ lời gọi, nơi sử dụng và ca kiểm chứng; một hàm trong context chưa tự được chia sẻ toàn hệ thống.

Với thời gian, cùng mốc cho 0 phút; 23:50 ngày đầu tới 00:10 ngày sau trong cùng cơ sở thời gian cho 20 phút; mốc sau nhỏ hơn mốc trước cho null theo hàm minh họa và cần đối soát, không lấy trị tuyệt đối. Các giá trị phải là ngày giờ đầy đủ, không chỉ chuỗi giờ.

## 14. Bài thực hành phần B: dùng lại hàm và đo kết quả thực tế

### Đề bài

Có sáu lượt giả lập khác nhau. Số tiền là giá trị số, đơn vị đồng; các mốc đều ngày 2026-12-15, offset +07:00, mốc chốt 10:00. Khi dùng hàm thời gian, tạo giá trị ngày giờ FEEL đầy đủ. Dữ liệu điều kiện/lần phân công đầu tiên và trạng thái mở được giả định đủ; dấu “—” không phải 0.

| Lượt | Tiền | Chứng từ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| U01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| U02 | 20.000.000 | Đủ; sau sai cấp có chuyển lại | Trưởng bộ phận | 09:05 | 09:25 |
| U03 | 0 | Dừng trước chứng từ/chọn cấp | Chưa chọn | — | — |
| U04 | 25.000.000 | Thiếu; trả trước chọn cấp | Chưa chọn | — | — |
| U05 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| U06 | 18.000.000 | Đủ; xác nhận chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:20 | — |

Không có mốc đúng cấp bắt đầu sau chuyển lại của U02. Chưa có ai đã duyệt cuối cùng.

Thực hiện:

- Nêu kết quả đánh giá cho từng lượt, giữ điều kiện tiền trước và không chọn cấp cho U04.
- So cấp yêu cầu với cấp thực tế trên nhóm đủ điều kiện.
- Tính sai cấp lần đầu trên các lượt hợp lệ, đủ chứng từ có phân công đầu tiên.
- Dùng cùng hàm `elapsedMinutes` cho các chờ hoàn tất, rồi cho tuổi chờ mở U06; nêu vì sao hai loại kết quả phải tách.
- Tính chờ hoàn tất trung bình và báo tuổi chờ mở.
- Nêu dữ liệu không thể suy ra từ các hàm: đúng cấp bắt đầu sau chuyển, người đã duyệt hoặc SLA.

### Gợi ý tự đối chiếu

**Điều kiện/cấp.** U01/U02/U05/U06 hợp lệ và đủ, cấp mong đợi lần lượt HEAD, DIRECTOR, DIRECTOR, HEAD. U03 không đạt tiền nên không đi tiếp. U04 tiền hợp lệ nhưng thiếu nên kết luận cần trả bổ sung trước chọn cấp, không tạo DIRECTOR sẵn. Hàm không tự thực hiện việc trả hoặc phân công.

**Sai cấp.** U02 sai ở mốc 20 triệu. Có một sai trên bốn lượt đủ điều kiện có phân công đầu tiên, tỷ lệ 1/4 = 25%. U03/U04 không thuộc mẫu số. Sửa sau không xóa sai lần đầu của tập lịch sử.

**Thời gian.** Chờ ở người nhận lần đầu U01/U02/U05 là 10,20,30 phút, trung bình 20 phút. U06 có tuổi chờ mở 40 phút tại 10:00. Cùng hàm tính khoảng nhưng tham số cuối và ý nghĩa khác: bắt đầu thật cho chờ hoàn tất, mốc chốt cho tuổi chờ mở đã xác nhận. Báo riêng, không điền 0 hoặc đưa 40 vào trung bình như đã bắt đầu.

**Giới hạn.** Không có mốc đúng cấp bắt đầu sau chuyển U02 nên chưa tính chờ tới lúc đó. Không có hành vi/danh tính/quyền lúc duyệt nên chưa biết ai đã chấp thuận cuối cùng. Chưa có SLA để gọi tuổi chờ 40 phút là vi phạm thời hạn. Một hàm đúng không tự tạo dữ liệu thực tế còn thiếu.

## 15. Quản lý thay đổi để logic dùng chung không lệch nghĩa

Khi sửa hàm, cần xác định đó là sửa biểu đạt, sửa triển khai cho đúng quy tắc hay thay ý nghĩa nghiệp vụ. Đổi `<20000000` thành `<=20000000` làm đổi cấp ở mốc; đó không phải một thay đổi trình bày vô hại.

Xem lại:

- Tên/thứ tự/kiểu tham số và các lời gọi theo tên hoặc vị trí.
- Kiểu/tập giá trị đầu ra và nơi tiêu thụ chuỗi/context.
- Miền sử dụng, nguồn/phiên bản và điều kiện do quy trình bảo đảm.
- Các ca biên, ngoài miền, dữ liệu thiếu và trạng thái chưa xảy ra.
- Những decision/BKM/quy trình/báo cáo dùng chung logic.
- Dữ liệu lịch sử và việc đang mở cần chính sách áp dụng được xác nhận.

Giữ lịch sử phiên bản để giải thích kết quả cũ, không áp logic mới ngược vào quá khứ rồi sửa cấp lần đầu thành đúng. Khi triển khai trong công cụ, kiểm chứng phiên bản thực sự được gọi, không chỉ biểu thức đã xem trên giấy.

Hàm có ích khi nó đóng gói một ý nghĩa ổn định với hợp đồng rõ. Tái sử dụng tốt giữ cùng điều kiện, kết quả và căn cứ ở các nơi gọi, đồng thời làm nhìn thấy những phần cần dữ liệu hoặc quyết định nghiệp vụ khác.