# Xác định ranh giới giữa quy tắc xác định và quyết định dựa trên mô hình dự đoán

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Tách điều kiện bắt buộc của nghiệp vụ khỏi thông tin do mô hình dự đoán cung cấp.
- Đặc tả một quyết định lai gồm kiểm tra hợp lệ, áp dụng chính sách, dự đoán và lựa chọn hành động.
- Chọn điểm đặt quy tắc trong quy trình BPMN, diễn đạt logic bằng bảng quyết định kiểu DMN và phân công chủ sở hữu.
- Viết tiêu chí nghiệm thu, cơ chế dự phòng và chỉ số đánh giá để việc dùng mô hình không làm sai cấp duyệt.

Đối với Business Analyst (BA), câu hỏi quan trọng không chỉ là “có thể dự đoán điều này không?”, mà còn là “kết quả dự đoán được phép thay đổi điều gì?”. Một mô hình hữu ích vẫn có thể tạo ra quy trình sai nếu được giao quyền vượt khỏi chính sách nghiệp vụ.

## 1. Ba lớp cần tách riêng

Giả sử doanh nghiệp muốn số hóa xử lý phiếu đề nghị thanh toán. Có ba câu hỏi khác nhau:

1. **Phiếu có được đi tiếp không?** Số tiền phải hợp lệ và hồ sơ phải đủ chứng từ.
2. **Ai có thẩm quyền duyệt?** Cấp duyệt do chính sách về số tiền quy định.
3. **Phiếu nào có khả năng chờ lâu?** Có thể dùng mô hình dự đoán để hỗ trợ theo dõi.

Hai câu đầu có thể đặc tả thành quy tắc xác định. Câu thứ ba là ước lượng về một kết quả chưa biết.

| Lớp | Ví dụ | Căn cứ | Đầu ra |
|---|---|---|---|
| Ràng buộc dữ liệu | Số tiền là số nguyên dương | Định nghĩa phiếu hợp lệ | Hợp lệ hoặc không hợp lệ |
| Chính sách quyết định | Dưới 20 triệu đồng do trưởng bộ phận duyệt | Quy định về thẩm quyền | Cấp duyệt bắt buộc |
| Dự đoán | Khả năng chờ quá 24 giờ | Mẫu dữ liệu lịch sử và mô hình đã được đánh giá | Điểm hoặc xác suất ước lượng |
| Chính sách sử dụng dự đoán | Điểm từ ngưỡng đã chọn thì đưa vào danh sách cần theo dõi | Quyết định của chủ quy trình | Hành động hỗ trợ, trong phạm vi cho phép |

“Quy tắc xác định” có nghĩa là cùng dữ liệu đã chuẩn hóa và cùng phiên bản quy tắc thì cho cùng kết quả. Nó không có nghĩa quy tắc luôn phản ánh đúng thực tế: doanh nghiệp vẫn có thể ban hành một chính sách chưa hợp lý hoặc hệ thống nhận dữ liệu sai.

Ngược lại, một lần suy luận của mô hình cũng có thể cho kết quả lặp lại với cùng đầu vào và cùng phiên bản. Ranh giới nằm ở **ý nghĩa và căn cứ của kết quả**, không nằm ở việc chương trình có dùng ngẫu nhiên hay không. Điểm dự đoán biểu thị điều mô hình ước lượng từ dữ liệu; nó không tự tạo ra thẩm quyền hay một sự thật đã được xác nhận.

## 2. Phân loại quyết định trước khi chọn công nghệ

### 2.1. Giữ bằng quy tắc khi có nghĩa vụ rõ ràng

Ưu tiên quy tắc xác định cho:

- Giới hạn thẩm quyền, điều kiện đủ, điều kiện loại trừ.
- Phép tính số tiền và các bất biến như không hoàn vượt số đã thanh toán.
- Tính duy nhất của một yêu cầu và xử lý yêu cầu gửi lại.
- Trạng thái được phép chuyển và điều kiện chuyển trạng thái.
- Các ngưỡng đã được chủ quy trình phê duyệt.

Ví dụ, với đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng, tổng hoàn hợp lệ là 500.000 đồng. Nếu yêu cầu hoàn thứ hai được gửi trùng, hệ thống phải nhận biết đó là cùng một yêu cầu để không cộng thêm 200.000 đồng. Đây là trách nhiệm của định danh yêu cầu, lưu vết và kiểm soát giao dịch; không phải bài toán “dự đoán yêu cầu này có lẽ bị trùng”.

Mô hình có thể gắn cờ các yêu cầu khác mã nhưng đáng ngờ để con người kiểm tra. Nó không thay thế được việc bảo đảm một yêu cầu cùng mã không được thực hiện hai lần.

### 2.2. Cân nhắc mô hình khi câu trả lời vốn không chắc chắn

Mô hình có thể phù hợp khi cần:

- Ước lượng khả năng một phiếu chờ lâu.
- Dự báo khối lượng hồ sơ tuần tới để bố trí nhân sự.
- Xếp hạng trường hợp có khả năng cần kiểm tra thêm.
- Dự báo thời gian hoàn thành từ các yếu tố thay đổi theo vận hành.

Trước khi đề xuất mô hình, BA cần xác định được:

- Sự kiện cần dự đoán và thời hạn dự đoán.
- Dữ liệu đầu vào có sẵn đúng lúc ra quyết định.
- Dữ liệu kết quả thực tế để đánh giá sau này.
- Hành động có thể thực hiện khi nhận dự đoán.
- Chi phí của dự đoán sai và người chịu trách nhiệm.

Nếu chưa có dữ liệu đáng tin cậy, lựa chọn hợp lý có thể là thu thập dữ liệu trước và dùng một cách theo dõi đơn giản trong thời gian chờ. Không có yêu cầu nào bắt buộc phải dùng mô hình chỉ vì quy trình đang được số hóa.

### 2.3. Bốn câu hỏi xác định ranh giới

| Câu hỏi BA đặt ra | Nếu câu trả lời là “có” | Hướng xử lý |
|---|---|---|
| Có chính sách quy định chính xác kết quả cho trường hợp này không? | Có quy định cấp duyệt theo số tiền | Đặc tả quy tắc; không để mô hình tự thay chính sách |
| Cần ước lượng một kết quả chưa biết từ dữ liệu không? | Chưa biết phiếu nào sẽ chờ quá 24 giờ | Cân nhắc mô hình và kiểm chứng chất lượng |
| Dự đoán sai có thể làm bỏ qua điều kiện bắt buộc không? | Điểm thấp bị dùng để bỏ kiểm tra chứng từ | Đặt hàng rào quy tắc trước mô hình |
| Khi mô hình không trả lời, nghiệp vụ có tiếp tục được không? | Vẫn xác định được cấp duyệt bằng số tiền | Giữ luồng chính; bỏ phần hỗ trợ hoặc chuyển xử lý thủ công có kiểm soát |

## 3. Tình huống xuyên suốt: phân cấp duyệt phiếu

### 3.1. Dữ kiện nghiệp vụ bắt buộc

Quy trình dùng các quy định sau:

1. Trước tiên kiểm tra số tiền phải là **số nguyên dương**.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ và đủ chứng từ:
   - Dưới **20.000.000 đồng**: trưởng bộ phận duyệt.
   - Từ **20.000.000 đồng**: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

“Chọn cấp duyệt” chỉ là phân công người có thẩm quyền. Phiếu được phân đúng cấp chưa đồng nghĩa với đã được chấp thuận thanh toán.

Trong bài này, số tiền dùng đơn vị đồng. Giá trị rỗng, không phải số, số âm, bằng 0 hoặc có phần thập phân đều không hợp lệ. Nếu dữ liệu đến dưới dạng văn bản, hợp đồng dữ liệu phải quy định cách chuyển đổi trước khi kiểm tra; không tự làm tròn hoặc đoán dấu phân cách.

“Đủ chứng từ” được xác định bằng danh sách chứng từ bắt buộc đã được thống nhất. Trong bài thực hành, trường này đã được cung cấp là Có hoặc Không; không dùng dự đoán để biến “Không” thành “Có”.

### 3.2. Bảng quyết định nghiệp vụ

Đầu vào dẫn xuất `so_tien_hop_le` được tính trước khi so sánh ngưỡng. Với tiền không hợp lệ, không đánh giá các nhánh cấp duyệt.

| Quy tắc | Số tiền hợp lệ | Đủ chứng từ | Khoảng tiền, chỉ xét khi hợp lệ | Kết quả xử lý | Cấp duyệt |
|---|---|---|---|---|---|
| R1 | Không | Không xét | Không xét | Báo lỗi dữ liệu, yêu cầu sửa phiếu | Không có |
| R2 | Có | Không | Bất kỳ số nguyên dương | Trả bổ sung chứng từ | Chưa chọn |
| R3 | Có | Có | Nhỏ hơn 20.000.000 | Chuyển duyệt | Trưởng bộ phận |
| R4 | Có | Có | Từ 20.000.000 trở lên | Chuyển duyệt | Giám đốc |

Có thể chuyển bảng này sang DMN với chính sách khớp duy nhất (Unique): mỗi tổ hợp đầu vào hợp lệ chỉ khớp một hàng. Đây là bảng trình bày nghiệp vụ, chưa phải cú pháp thực thi của một công cụ DMN cụ thể.

Thứ tự nghiệp vụ vẫn phải được bảo toàn: kiểm tra số tiền, kiểm tra chứng từ, rồi mới phân cấp. Không tạo trước một tác vụ cho giám đốc ở phiếu 24 triệu đồng đang thiếu chứng từ rồi mới “thu hồi” tác vụ đó. Cách làm ấy phát sinh thông báo, hàng chờ và số đo không cần thiết.

### 3.3. Bổ sung dự đoán mà không đổi thẩm quyền

Giả sử doanh nghiệp thử nghiệm mô hình ước lượng:

> Với phiếu đã đủ điều kiện chuyển duyệt, khả năng thời gian chờ từ lúc phân công đến lúc bắt đầu xử lý vượt 24 giờ là bao nhiêu?

Mô hình trả `p_wait_gt_24h`, giá trị từ 0 đến 1. Ví dụ 0,86 là ước lượng của mô hình về sự kiện đã định nghĩa, không phải sự bảo đảm phiếu đó sẽ chờ lâu. Chỉ nên diễn giải như xác suất khi cách xây dựng và đánh giá mô hình hỗ trợ cách diễn giải ấy.

Quy ước thử nghiệm của bài học, không phải quy định nghiệp vụ gốc:

- Điểm từ 0,80 trở lên: đề xuất đưa vào danh sách **ưu tiên theo dõi**.
- Điểm dưới 0,80: theo dõi thông thường.
- Không có kết quả hoặc đầu vào ngoài phạm vi đã kiểm chứng: theo dõi thông thường và ghi nhận lý do không sử dụng dự đoán.
- Chỉ gọi mô hình cho phiếu đã qua điều kiện hợp lệ và đủ chứng từ.

Ngưỡng 0,80 dùng để luyện đặc tả. Khi triển khai thật, chủ quy trình phải chọn ngưỡng theo chi phí bỏ sót, số cảnh báo sai và năng lực theo dõi, không sao chép ngưỡng chỉ vì nó xuất hiện trong ví dụ.

Dù điểm là 0,99 hay 0,01, phiếu đủ chứng từ trị giá 20 triệu đồng vẫn phải chuyển giám đốc. Dù mô hình cho rằng hồ sơ “rất ít rủi ro”, phiếu thiếu chứng từ vẫn phải trả bổ sung.

## 4. Thiết kế luồng quyết định lai

```mermaid
flowchart TD
    A[Nhận phiếu] --> B{Số tiền là số nguyên dương?}
    B -- Không --> C[Báo lỗi dữ liệu]
    B -- Có --> D{Đủ chứng từ?}
    D -- Không --> E[Trả bổ sung]
    D -- Có --> F[Áp dụng quy tắc cấp duyệt]
    F --> G[Phân công đúng cấp và ghi thời điểm]
    G --> H[Lấy dự đoán hỗ trợ theo dõi]
    H --> I{Kết quả dùng được?}
    I -- Có --> J[Áp dụng ngưỡng theo dõi]
    I -- Không --> K[Theo dõi thông thường, ghi lý do]
    J --> L[Người có thẩm quyền xử lý]
    K --> L
```

Khi mô hình chậm hoặc lỗi, không để nó chặn việc phân công đúng cấp. Sơ đồ thể hiện thứ tự logic; triển khai có thể gọi phần dự đoán bất đồng bộ sau khi phân công. Cần thống nhất thời điểm lấy đặc trưng để dữ liệu dự đoán và dữ liệu đo lường cùng nói về một mốc nghiệp vụ.

Trong BPMN, BA có thể mô tả kiểm tra dữ liệu, cổng quyết định về chứng từ, tác vụ áp dụng quy tắc cấp duyệt và tác vụ lấy dự đoán riêng biệt. Quy tắc phân cấp có thể nằm trong quyết định DMN. Mô hình dự đoán là một dịch vụ cung cấp đầu vào cho quyết định theo dõi, không trực tiếp thay thế toàn bộ quy trình.

### Hai đầu ra cần tách thành hai trường

Không dùng một trường chung như `decision = APPROVE` để chứa cả kết quả phân cấp và nhận định của mô hình.

Ví dụ hợp đồng đầu ra cho phiếu đã đủ điều kiện:

```json
{
  "ticket_id": "A06",
  "routing": {
    "result": "ROUTE",
    "approver_role": "DIRECTOR",
    "rule_version": "routing-v1"
  },
  "prediction": {
    "status": "AVAILABLE",
    "target": "WAIT_GT_24H",
    "score": 0.86,
    "model_version": "wait-model-v1"
  },
  "follow_up": {
    "mode": "PRIORITY_REVIEW",
    "policy_version": "follow-up-v1"
  },
  "approval_status": "PENDING"
}
```

`PRIORITY_REVIEW` ở đây là nhãn theo dõi, không phải lệnh tự duyệt hoặc đổi người duyệt. Cần ghi rõ nghĩa này trong từ điển dữ liệu và trên giao diện để người dùng không suy diễn.

## 5. Hồ sơ yêu cầu BA cần chốt

### 5.1. Sổ đăng ký quyết định

| Mục | Quyết định phân cấp | Dự đoán chờ lâu | Quyết định theo dõi |
|---|---|---|---|
| Câu hỏi | Ai có quyền duyệt? | Phiếu có khả năng chờ quá 24 giờ không? | Có cần đưa vào danh sách ưu tiên theo dõi không? |
| Đầu vào | Tiền hợp lệ, trạng thái chứng từ, số tiền | Đặc trưng có sẵn tại mốc dự đoán | Điểm dùng được, ngưỡng theo dõi |
| Căn cứ | Chính sách nghiệp vụ | Dữ liệu và phiên bản mô hình | Chính sách sử dụng dự đoán |
| Chủ sở hữu nghiệp vụ | Chủ quy trình thanh toán | Chủ quy trình xác nhận mục tiêu; nhóm dữ liệu chịu trách nhiệm kỹ thuật mô hình | Chủ quy trình vận hành |
| Khi thiếu kết quả | Không được tự đoán cấp duyệt | Ghi nhận không có dự đoán | Theo dõi thông thường trong bài này |
| Được phép thay đổi | Người được phân công theo đúng chính sách | Thông tin ước lượng | Nhãn theo dõi, không đổi cấp duyệt |

BA làm rõ và liên kết các quyết định; BA không tự đặt ngưỡng thẩm quyền hoặc tự cho mô hình quyền bỏ qua kiểm soát.

### 5.2. Hợp đồng dữ liệu và quyền sở hữu

Đặc tả tối thiểu phải trả lời:

- Ai cung cấp số tiền và ai xác nhận đủ chứng từ?
- Đơn vị tiền tệ, kiểu dữ liệu và quy tắc kiểm tra là gì?
- Dự đoán áp dụng tại thời điểm nào? Bao lâu thì kết quả không còn dùng được?
- Trạng thái lỗi, hết thời gian chờ, ngoài phạm vi dữ liệu được thể hiện ra sao?
- Hệ thống nào tạo tác vụ duyệt, hệ thống nào chỉ cung cấp điểm?
- Khi tiền hoặc chứng từ thay đổi, có tính lại quyết định không? Tác vụ cũ được đóng hoặc thay thế thế nào?

Ví dụ phân trách nhiệm: hệ thống quản lý phiếu chịu trách nhiệm dữ liệu hồ sơ; thành phần quy tắc chịu trách nhiệm kết quả phân cấp; dịch vụ dự đoán chịu trách nhiệm điểm và siêu dữ liệu mô hình; hệ thống luồng việc chịu trách nhiệm tạo tác vụ đúng cấp và chống tạo trùng. Một dịch vụ dự đoán không nên có quyền ghi trực tiếp vào trạng thái “đã duyệt”.

Nếu phiếu sửa từ 19 triệu lên 21 triệu trước khi duyệt, quy trình phải kiểm tra và phân cấp lại theo dữ liệu mới. Một điểm dự đoán cũ không giữ nguyên được thẩm quyền cũ. Cần lưu phiên bản hồ sơ dùng cho từng quyết định để tránh ghép kết quả của hai phiên bản khác nhau.

### 5.3. Giới hạn can thiệp của con người

“Có con người trong vòng quyết định” phải được đặc tả cụ thể:

- Người vận hành có thể thay đổi nhãn theo dõi vì biết thông tin mới và phải ghi lý do.
- Người vận hành không được hạ cấp duyệt trái chính sách chỉ vì mô hình đánh giá điểm thấp.
- Nếu có cơ chế ngoại lệ hoặc ủy quyền, phải được chủ quy trình xác nhận riêng, có điều kiện và lưu vết. Không tự suy ra ngoại lệ từ bài học này.
- Giao diện cần hiển thị nguồn của kết quả: “Theo quy tắc số tiền” khác với “Mô hình ước lượng”.

## 6. Nghiệm thu hai loại logic theo hai cách

### 6.1. Kiểm thử quy tắc: kết quả phải khớp chính xác

Bộ kiểm thử cần gồm:

- Tiền âm, 0, rỗng, không phải số và có phần thập phân.
- Tiền không hợp lệ đồng thời thiếu chứng từ: trả lỗi tiền trước.
- Tiền hợp lệ nhưng thiếu chứng từ: chưa chọn cấp duyệt.
- Hai giá trị biên 19.999.999 và 20.000.000 đồng.
- Cùng một phiếu với điểm mô hình thấp, cao, thiếu hoặc lỗi: cấp duyệt không đổi.
- Gửi lại cùng một thao tác phân công: không tạo thêm tác vụ duyệt trùng.

Ví dụ tiêu chí nghiệm thu:

```text
Cho phiếu có số tiền 20.000.000 đồng và đủ chứng từ
Khi hệ thống xác định cấp duyệt
Thì cấp duyệt là Giám đốc
Và trạng thái phê duyệt vẫn là Đang chờ
Và điểm dự đoán không được làm đổi cấp duyệt.
```

```text
Cho phiếu có số tiền 24.000.000 đồng nhưng thiếu chứng từ
Khi hệ thống tiếp nhận
Thì phiếu được trả bổ sung
Và chưa tạo tác vụ duyệt cho bất kỳ cấp nào
Và chưa sử dụng mô hình theo dõi của bài này.
```

### 6.2. Đánh giá mô hình: dùng tập dữ liệu và tiêu chí tổng hợp

Không nghiệm thu mô hình bằng yêu cầu “mọi dự đoán phải đúng”. Cần xác định trước:

- Nhãn kết quả: chờ hơn 24 giờ theo hai mốc nào.
- Tập đánh giá tách khỏi dữ liệu dùng để xây dựng mô hình; ưu tiên phản ánh giai đoạn sử dụng dự kiến.
- Tỷ lệ phát hiện phiếu thật sự chờ lâu và tỷ lệ cảnh báo đúng trong các phiếu bị gắn cờ.
- Nếu dùng điểm như xác suất, mức phù hợp giữa điểm và tỷ lệ xảy ra thực tế trên nhiều trường hợp tương tự.
- Số cảnh báo mỗi ngày và khả năng xử lý của đội vận hành.
- Chất lượng theo nhóm hồ sơ hoặc đơn vị có đủ mẫu, thay vì chỉ nhìn trung bình toàn bộ.

Tránh rò rỉ dữ liệu: nếu dự đoán ở thời điểm phân công, không dùng “thời gian duyệt thực tế” hoặc “số lần nhắc phát sinh sau phân công” làm đầu vào. Những dữ liệu ấy chỉ biết sau thời điểm cần dự đoán.

Phiếu chưa bắt đầu xử lý tại lúc chốt báo cáo chưa có thời gian chờ hoàn chỉnh. Không tự gán chúng là “không chờ lâu”. Nếu đã qua 24 giờ, có thể xác nhận sự kiện vượt 24 giờ; nếu chưa qua thì nhãn còn chưa xác định.

### 6.3. Phân biệt chất lượng dự đoán với giá trị kinh doanh

Mô hình dự đoán tốt chưa chứng minh việc theo dõi ưu tiên làm giảm thời gian chờ. Ngược lại, một đợt cải thiện thời gian chờ có thể do tăng nhân sự, không phải nhờ mô hình.

BA nên có ba nhóm thước đo:

1. **Tuân thủ:** sai cấp duyệt, tạo tác vụ khi chưa đủ điều kiện, bỏ qua kiểm tra bắt buộc.
2. **Dự đoán:** phát hiện chờ lâu, cảnh báo sai, độ phù hợp của điểm, tỷ lệ có kết quả dùng được.
3. **Giá trị vận hành:** thời gian chờ, tỷ lệ vượt mục tiêu, công sức theo dõi và tác động đến nhóm không được ưu tiên.

Khi thử nghiệm, có thể chạy ở chế độ chỉ ghi nhận dự đoán mà chưa tác động quy trình. Nếu sau đó thử hành động ưu tiên, phải thiết kế so sánh phù hợp và ghi lại các thay đổi đồng thời.

## 7. Bài thực hành: phát hiện ranh giới bị vượt

### 7.1. Đề bài

Nhóm triển khai đề xuất:

> Nếu điểm dự đoán chờ quá 24 giờ từ 0,80 trở lên thì chuyển mọi phiếu cho giám đốc. Nếu điểm thấp hơn, cho trưởng bộ phận xử lý. Nếu phiếu thiếu chứng từ nhưng điểm thấp, vẫn cho vào luồng duyệt để tiết kiệm thời gian.

Hãy thay đề xuất này bằng một đặc tả đúng.

Dùng quy định nghiệp vụ tại mục 3 và quy ước theo dõi thử nghiệm sau:

- Chỉ dùng điểm khi phiếu hợp lệ, đủ chứng từ, có điểm trong khoảng 0–1 và đầu vào thuộc phạm vi đã kiểm chứng.
- Điểm dùng được từ 0,80 trở lên: ưu tiên theo dõi.
- Điểm thấp hơn hoặc không dùng được: theo dõi thông thường.
- Các quy ước này không sửa chính sách cấp duyệt.

Dữ liệu hoàn toàn giả lập:

| Mã phiếu | Số tiền (đồng) | Đủ chứng từ | Điểm dự đoán | Tình trạng dự đoán |
|---|---:|---|---:|---|
| A01 | 0 | Có | 0,90 | Có kết quả |
| A02 | 1.500.000,5 | Không | 0,10 | Có kết quả |
| A03 | 18.000.000 | Không | 0,94 | Có kết quả |
| A04 | 19.999.999 | Có | 0,91 | Có kết quả, trong phạm vi |
| A05 | 20.000.000 | Có | 0,22 | Có kết quả, trong phạm vi |
| A06 | 24.000.000 | Có | 0,86 | Có kết quả, trong phạm vi |
| A07 | 8.000.000 | Có | Không có | Dịch vụ không phản hồi |
| A08 | 12.000.000 | Có | 0,81 | Đầu vào ngoài phạm vi đã kiểm chứng |

Điểm ở A01–A03 được đưa vào để kiểm tra khả năng bỏ qua dữ liệu không phù hợp. Luồng đúng không sử dụng chúng, và không cần gọi mô hình cho các phiếu này.

Nhật ký của một lần chạy hiện tại, chỉ với năm phiếu đã hợp lệ và đủ chứng từ:

| Mã phiếu | Cấp được phân công lần đầu | Thời gian từ phân công đến lần bắt đầu xử lý đầu tiên (giờ) |
|---|---|---:|
| A04 | Giám đốc | 30 |
| A05 | Trưởng bộ phận | 6 |
| A06 | Giám đốc | 18 |
| A07 | Trưởng bộ phận | 4 |
| A08 | Trưởng bộ phận | 10 |

Trong bài này:

- Thời gian chờ tính theo giờ liên tục, không loại giờ ngoài hành chính.
- Mốc đầu là thời điểm phân công lần đầu sau khi đủ điều kiện; mốc cuối là thời điểm người được phân công bắt đầu xử lý lần đầu.
- “Sai cấp” là cấp được phân công lần đầu khác cấp bắt buộc theo số tiền tại thời điểm phân công.
- Cả năm phiếu đã có mốc bắt đầu xử lý. Không có trường hợp chưa hoàn tất thời gian chờ.

Yêu cầu:

1. Chỉ ra các điểm đề xuất triển khai đã vượt ranh giới.
2. Lập đầu ra đúng cho tám phiếu: kết quả xử lý, cấp duyệt và cách theo dõi.
3. Tính tỷ lệ sai cấp, thời gian chờ trung bình và tỷ lệ chờ quá 24 giờ trong nhật ký.
4. Viết hai tiêu chí nghiệm thu chứng minh mô hình không được thay chính sách.
5. Đề xuất dữ liệu cần lưu để phân biệt thay đổi quy tắc với thay đổi mô hình.

Dừng tại đây để tự làm trước khi xem phần đối chiếu.

## 8. Tự đối chiếu

### 8.1. Những sai sót trong đề xuất

- Dùng dự đoán chờ lâu để quyết định thẩm quyền, trong khi thẩm quyền đã có quy tắc theo số tiền.
- Bỏ qua điều kiện chứng từ vì điểm thấp.
- Không giữ bước kiểm tra số nguyên dương trước mọi quyết định khác.
- Không quy định trường hợp mô hình lỗi hoặc dữ liệu ngoài phạm vi.
- Có nguy cơ coi gắn cờ theo dõi là quyết định chấp thuận phiếu.

### 8.2. Kết quả đúng

| Phiếu | Kết quả xử lý | Cấp duyệt | Theo dõi bằng mô hình | Giải thích |
|---|---|---|---|---|
| A01 | Báo lỗi dữ liệu | Không có | Không áp dụng | Tiền bằng 0 |
| A02 | Báo lỗi dữ liệu | Không có | Không áp dụng | Tiền có phần thập phân; chưa xét chứng từ |
| A03 | Trả bổ sung | Chưa chọn | Không áp dụng | Tiền hợp lệ nhưng thiếu chứng từ |
| A04 | Chuyển duyệt | Trưởng bộ phận | Ưu tiên | Dưới 20 triệu; điểm 0,91 dùng được |
| A05 | Chuyển duyệt | Giám đốc | Thông thường | Đúng ngưỡng 20 triệu; điểm thấp không hạ cấp |
| A06 | Chuyển duyệt | Giám đốc | Ưu tiên | Từ 20 triệu; điểm 0,86 dùng được |
| A07 | Chuyển duyệt | Trưởng bộ phận | Thông thường, ghi lỗi dự đoán | Dịch vụ lỗi không chặn phân công |
| A08 | Chuyển duyệt | Trưởng bộ phận | Thông thường, ghi ngoài phạm vi | Không dùng điểm 0,81 dù vượt ngưỡng |

### 8.3. Tính các chỉ số

Hai phiếu sai cấp là A04 và A05.

```text
Tỷ lệ sai cấp
= số phiếu phân công lần đầu sai cấp / số phiếu đủ điều kiện đã được phân công
= 2 / 5
= 40%

Thời gian chờ trung bình
= (30 + 6 + 18 + 4 + 10) / 5
= 68 / 5
= 13,6 giờ

Tỷ lệ chờ quá 24 giờ
= 1 / 5
= 20%
```

Không đưa A01–A03 vào mẫu số của tỷ lệ sai cấp vì chúng chưa được phép phân công. Nếu hệ thống vẫn tạo tác vụ cho các phiếu ấy, cần ghi thêm vi phạm “phân công khi chưa đủ điều kiện”, không làm biến mất vi phạm bằng cách lọc khỏi báo cáo.

Chỉ số thời gian chờ này kết thúc khi người được phân công bắt đầu xử lý, kể cả khi phân sai cấp. Vì vậy, mức chờ 6 giờ của A05 không chứng minh quy trình đúng hoặc nhanh đến người có thẩm quyền. Nếu cần đo thời gian đến khi bắt đầu xử lý **đúng cấp**, phải bổ sung mốc tương ứng; không suy ra từ nhật ký hiện có.

Năm phiếu chỉ phục vụ kiểm tra cách tính. Chưa đủ căn cứ kết luận chất lượng mô hình hoặc tác động của việc ưu tiên theo dõi.

### 8.4. Hai tiêu chí nghiệm thu mẫu

- Khi A04 có điểm 0,91, hệ thống vẫn phân công trưởng bộ phận và chỉ gắn nhãn ưu tiên theo dõi. Thay điểm thành 0,10 không đổi cấp duyệt.
- Khi A03 thiếu chứng từ, hệ thống trả bổ sung, không tạo tác vụ duyệt và không sử dụng điểm 0,94 để chuyển giám đốc.

Bộ kiểm thử đầy đủ vẫn cần trường hợp đúng 20 triệu đồng và dự đoán không dùng được như mục 6.

### 8.5. Dữ liệu lưu vết tối thiểu

Mỗi quyết định nên gắn với:

- Mã phiếu và phiên bản hồ sơ.
- Số tiền, đơn vị, kết quả kiểm tra hợp lệ và trạng thái đủ chứng từ.
- Kết quả quy tắc, mã quy tắc khớp và phiên bản quy tắc.
- Điểm, trạng thái sử dụng được, phiên bản mô hình và thời điểm dự đoán.
- Phiên bản chính sách ngưỡng theo dõi.
- Cấp phân công thực tế, thời điểm phân công và bắt đầu xử lý.
- Can thiệp của con người, người thực hiện, lý do và thời điểm.

Chỉ lưu dữ liệu cần thiết và phân quyền theo trách nhiệm. Tách phiên bản quy tắc, mô hình và chính sách theo dõi giúp truy ra nguyên nhân: sai cấp do logic phân cấp, do tích hợp ghi sai vai trò, hay do người vận hành sửa trái quy định.

## 9. Checklist trước khi chốt yêu cầu

- [ ] Mỗi quyết định có câu hỏi, đầu vào, đầu ra và chủ sở hữu rõ ràng.
- [ ] Điều kiện hợp lệ được kiểm tra trước điều kiện hồ sơ và phân cấp.
- [ ] Quy tắc bắt buộc không bị mô hình hoặc giao diện vô tình ghi đè.
- [ ] “Phân công”, “ưu tiên theo dõi” và “phê duyệt” là các khái niệm riêng.
- [ ] Mục tiêu dự đoán gắn với mốc thời gian và dữ liệu sẵn có lúc sử dụng.
- [ ] Có cách xử lý khi thiếu dự đoán, lỗi dịch vụ và ngoài phạm vi.
- [ ] Kiểm thử biên quy tắc tách khỏi đánh giá chất lượng mô hình.
- [ ] Đã định nghĩa mẫu số, mốc đo và cách xử lý hồ sơ đang chờ.
- [ ] Có lưu vết phiên bản, quyền can thiệp và khả năng quay về theo dõi thông thường.

**Điểm cần nhớ:** Quy tắc xác định giữ các nghĩa vụ và giới hạn mà tổ chức đã cam kết. Mô hình dự đoán cung cấp thông tin về điều chưa chắc chắn. BA phải làm rõ đường nối giữa hai phần: dự đoán nào được dùng, hành động nào được phép, và những kiểm soát nào tuyệt đối không được bỏ qua.
