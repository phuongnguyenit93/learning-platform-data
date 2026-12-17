# Liên kết mô hình DMN với quy trình BPMN và yêu cầu

DMN giúp diễn đạt câu trả lời của một quyết định; BPMN giúp tổ chức công việc và sử dụng câu trả lời đó. Để triển khai, nhóm còn cần yêu cầu xác định dữ liệu, điều kiện gọi, cách ánh xạ và bằng chứng. Nếu ba phần không nối rõ, một bảng quyết định đúng vẫn có thể bị gọi quá sớm hoặc đưa kết quả đến sai nơi.

Bài học hướng dẫn xây liên kết từ căn cứ nghiệp vụ đến DMN, hoạt động BPMN, yêu cầu và tiêu chí nghiệm thu. Tình huống xuyên suốt là duyệt phiếu đề nghị chi. Các mã mô hình, trường và hoạt động là quy ước thực hành, không phải tệp cấu hình đã được gắn với một công cụ thực thi cụ thể.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt trách nhiệm của DMN, BPMN và yêu cầu.
- Xác định vị trí gọi quyết định sau khi đầu vào đủ điều kiện.
- Viết hợp đồng dữ liệu và ánh xạ đầu ra sang luồng.
- Phân biệt chọn cấp, phân công và quyết định thực tế.
- Lập ma trận truy vết đến tiêu chí nghiệm thu.
- Phân loại lỗi nội dung quyết định và lỗi tích hợp/sử dụng.
- Gắn sự kiện BPMN với thời gian chờ và tỷ lệ sai cấp.

## 2. Ba thành phần cần nối

| Thành phần | Trả lời | Ví dụ |
|---|---|---|
| DMN | Với đầu vào này, kết quả quyết định là gì? | Phiếu đủ điều kiện đúng 20 triệu có cấp là giám đốc |
| BPMN | Ai làm gì, khi nào, theo nhánh nào? | Kiểm tra đầu vào, gọi quyết định, phân công, chờ và xem xét |
| Yêu cầu | Hành vi, dữ liệu và điều kiện nào phải được thực hiện/kiểm chứng? | Không chọn cấp khi thiếu chứng từ; giữ lần phân công đầu |

DMN không tự tạo quy trình tiếp nhận hoặc quyền của người duyệt. BPMN có một activity “Xác định cấp” chưa tự chỉ ra bảng logic nào được gọi. Một yêu cầu “tích hợp DMN” chưa đủ để biết đầu vào, kết quả và cách xử lý sai lệch.

Cần liên kết cả nghĩa nghiệp vụ lẫn cách thực hiện trong phạm vi giải pháp.

## 3. Căn cứ của quy trình duyệt chi

### 3.1. Quy tắc bắt buộc

1. Kiểm tra số tiền trước: phải là số nguyên dương. Số 0, âm và có phần thập phân không hợp lệ; không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn hoặc phân công cấp không đồng nghĩa đồng ý khoản chi. Bài chưa có danh mục chứng từ, SLA, ủy quyền hoặc chính sách tự duyệt.

### 3.2. Giả định tổ chức thực hành

- Người đề nghị lập, sửa và bổ sung.
- Kế toán tiếp nhận xác nhận chứng từ và theo dõi việc cần làm rõ.
- Hệ thống có thể kiểm tra số tiền, đánh giá cấp và tạo phân công.
- Cấp phù hợp thực hiện xem xét và quyết định.
- Sau gửi lại, kiểm tra bản hiện tại từ số tiền trước.
- Phạm vi kết thúc ở quyết định về phiếu, chưa gồm thanh toán.

Đây là một phương án phân công để mô tả; các vai trò cụ thể cần được xác nhận khi áp dụng thực tế.

## 4. Chọn quyết định DMN và ranh giới

Trong bài, quyết định chính có mã **D-TIER**:

> Với phiếu đã đủ điều kiện, cấp nào phải xem xét?

Nó nhận dữ liệu đã xác thực và trả vai trò. Bảng nội dung:

| Điều kiện trước | Số tiền đã xác thực | Cấp theo quy tắc |
|---|---:|---|
| Đủ điều kiện | < 20.000.000 đồng | Trưởng bộ phận |
| Đủ điều kiện | >= 20.000.000 đồng | Giám đốc |

Bảng minh họa nghĩa nghiệp vụ, chưa phải toàn bộ khai báo DMN thực thi.

Có thể có các decision khác cho kết quả kiểm tra hoặc trạng thái sẵn sàng nếu thiết kế cần. Tuy nhiên, mô hình bài không tự đánh giá nội dung mọi chứng từ; nó sử dụng kết quả xác nhận theo cùng lần gửi.

### 4.1. Đầu ra không tạo tác động

Thiết kế đề xuất D-TIER chỉ trả kết quả cấp và thông tin truy vết. Activity phân công tạo công việc riêng. Người duyệt mới ra quyết định về khoản chi.

Cách tách này giúp kiểm tra từng câu hỏi:

- Logic đã xác định cấp đúng chưa?
- Kết quả được dùng để phân công đúng chưa?
- Người thực tế quyết định có đúng vai trò không?

Không bắt buộc ba phần phải nằm ở ba hệ thống vật lý. Chúng cần rõ về ý nghĩa và bằng chứng.

### 4.2. Điều kiện bảo vệ

Luồng đúng chỉ gọi phần chọn cấp sau khi:

- Số tiền đã được xác nhận nguyên dương.
- Chứng từ đã được xác nhận đủ.
- Các kết quả thuộc đúng phiếu và lần gửi.

Hợp đồng của D-TIER cũng cần không phát ra vai trò nếu đầu vào không đáp ứng điều kiện. Lớp bảo vệ này không phải lý do gọi sớm để tính trước giám đốc cho phiếu thiếu chứng từ.

## 5. Xác định activity BPMN sử dụng DMN

### 5.1. Danh mục phần tử ở mức nghiệp vụ

| Mã | Thành phần | Vai trò trong ví dụ |
|---|---|---|
| A1 | Lập và gửi phiếu | Người đề nghị cung cấp dữ liệu |
| A2 | Kiểm tra số tiền | Tạo kết quả hợp lệ/không hợp lệ |
| G1 | Số tiền hợp lệ? | Rẽ nhánh theo kết quả A2 |
| A3 | Xác nhận chứng từ | Chỉ sau kết quả số tiền hợp lệ |
| G2 | Chứng từ đủ? | Thiếu thì bổ sung, đủ thì tiếp tục |
| A4 | Xác định cấp duyệt | Sử dụng D-TIER trong phạm vi đã đủ điều kiện |
| G3 | Cấp nào? | Định tuyến theo đầu ra vai trò |
| A5/A6 | Phân công trưởng bộ phận/giám đốc | Tạo nơi nhận và thời điểm |
| A7/A8 | Xem xét và quyết định | Cấp phù hợp thực hiện |
| E1 | Hoàn tất quyết định | Kết thúc phạm vi tương ứng |

A4 có thể được biểu diễn bằng business rule task khi giải pháp sử dụng cơ chế thực thi quy tắc. Ký hiệu đó chưa tự gắn activity với D-TIER, bộ dữ liệu hoặc một phiên bản.

G1/G2/G3 sử dụng kết quả đã có để định tuyến; chúng không tự thay công việc kiểm tra hoặc quyết định chấp thuận.

### 5.2. Luồng minh họa

Sơ đồ chữ sau **không phải bản vẽ đầy đủ ký pháp BPMN**:

```text
A1 Gửi phiếu
  -> A2 Kiểm tra số tiền -> G1
     -> Không hợp lệ: sửa và gửi lại
     -> Hợp lệ:
        A3 Xác nhận chứng từ -> G2
          -> Thiếu/chưa rõ: bổ sung hoặc làm rõ, gửi kiểm tra lại
          -> Đủ:
             A4 Sử dụng D-TIER
                -> G3: vai trò đầu ra
                   -> Trưởng bộ phận: A5 phân công -> A7 xem xét
                   -> Giám đốc: A6 phân công -> A8 xem xét
                -> Hợp nhánh thay thế nhau -> E1
```

Hai nhánh cấp là lựa chọn loại trừ nhau theo quy tắc. Không kích hoạt cả hai cấp hoặc dùng điểm hợp chờ cả hai khi chỉ một nhánh được chọn.

Trong mô hình một pool doanh nghiệp, các lane nội bộ dùng sequence flow. Việc gọi một thành phần quy tắc nội bộ không tự tạo một pool đối tác hoặc message flow giữa các lane.

## 6. Hợp đồng gọi quyết định

### 6.1. Nhận biết mô hình và activity

Một mô tả liên kết ở mức thiết kế:

```text
Activity quy trình: A4 — Xác định cấp duyệt
Decision sử dụng: D-TIER — Cấp duyệt của phiếu
Phạm vi: Phiếu đã đủ điều kiện của lần gửi hiện tại
Đầu ra dùng bởi: G3 và bước phân công tương ứng
Phiên bản: Theo cơ chế hiệu lực được xác nhận
```

Đây là hồ sơ thiết kế, không phải XML hoặc cú pháp cấu hình của một engine.

Khi triển khai, cần làm rõ cách công cụ nhận biết decision, chọn phiên bản, ánh xạ dữ liệu và xử lý kết quả. Không suy từ nhãn giống nhau rằng liên kết thực thi đã tồn tại.

### 6.2. Ánh xạ đầu vào

| Dữ liệu quy trình | Đầu vào logic | Ràng buộc nghĩa |
|---|---|---|
| Mã phiếu | caseId | Đúng đơn vị nghiệp vụ |
| Lần gửi/phiên bản | submissionVersion | Các kết quả thuộc cùng bản |
| Số tiền đã xác thực | amountVnd | Số nguyên dương, đồng Việt Nam |
| Kết quả số tiền | amountValidation | Đã xác nhận hợp lệ |
| Kết quả chứng từ | documentValidation | Đã xác nhận đủ |
| Tham chiếu kết quả kiểm tra | inputEvidenceRef | Có thể truy lại căn cứ |

Một trường tên “amount” chưa đủ nếu bên gửi dùng đơn vị khác. Không tự nhân, chia hoặc làm tròn để khớp kết quả.

Một cờ “đủ điều kiện” cũng chưa đủ nếu không nối được nó với đúng dữ liệu và lần gửi. Cần bằng chứng tạo cờ hoặc kết quả liên quan.

### 6.3. Ánh xạ đầu ra

| Đầu ra DMN | Dữ liệu được sử dụng | Ý nghĩa |
|---|---|---|
| Vai trò trả về | capDoDmnTraVe | Kết quả thành phần đã tính trong lần đó |
| Mã lần đánh giá | decisionEvaluationId | Nối đầu vào, đầu ra và phân công |
| Mã/phiên bản mô hình | decisionVersion | Tái hiện logic đã dùng |
| Quy tắc/căn cứ áp dụng nếu có | ruleRefs | Giải thích kết quả |

G3 đọc vai trò theo hợp đồng, không đoán qua chuỗi hiển thị hoặc vị trí một dòng trong bảng.

Nếu đầu ra không thuộc tập vai trò được hiểu, cần đường làm rõ/lỗi. Không tự đưa về giám đốc hoặc trưởng bộ phận.

### 6.4. Kết quả DMN không tự là bằng chứng kết quả đúng

Trường capDoDmnTraVe mô tả điều thành phần đã trả. Muốn khẳng định đúng, phải đối chiếu dữ liệu và quy tắc nguồn.

Nếu DMN trả trưởng bộ phận cho 20 triệu đủ điều kiện, rồi BPMN phân công đúng theo đầu ra đó, liên kết kỹ thuật có thể nhất quán nhưng hành vi vẫn sai căn cứ nghiệp vụ.

Cần phân biệt:

- Cấp đúng theo căn cứ.
- Cấp do DMN trả.
- Cấp phân công đầu thực tế.
- Người/vai trò thực tế quyết định.

## 7. Chuyển liên kết thành yêu cầu

### 7.1. Nhóm yêu cầu

| Loại | Nội dung minh họa |
|---|---|
| Quy tắc nghiệp vụ | Điều kiện số tiền, chứng từ và ngưỡng cấp |
| Hành vi chức năng | Chỉ gọi chọn cấp sau đủ điều kiện; dùng đầu ra để phân công |
| Dữ liệu | Kiểu, đơn vị, phiên bản và lịch sử |
| Xử lý chưa rõ | Không có kết quả hợp lệ thì chưa tạo phân công theo mặc định |
| Truy vết | Nối đánh giá, đầu vào, phân công và người quyết định |
| Đo lường | Giữ sự kiện vào hàng đợi, bắt đầu và hoàn tất |

Các yêu cầu về hiệu năng, khả dụng hoặc thời hạn xử lý cần được xác nhận riêng. Không lấy một số phút chờ nghiệp vụ làm thời gian phản hồi mặc định của quyết định, và không tự đặt SLA.

### 7.2. Ví dụ phát biểu

- R1: Số tiền phải được kiểm tra nguyên dương trước các bước tiếp theo; đầu vào không hợp lệ chưa được chọn cấp.
- R2: Phiếu thiếu chứng từ phải được bổ sung trước khi chọn cấp.
- R3: A4 sử dụng dữ liệu cùng lần gửi và mô hình quyết định trong phạm vi hiệu lực được xác nhận.
- R4: G3 và bước phân công sử dụng vai trò đầu ra theo hợp đồng; đầu ra không hợp lệ không được tự mặc định.
- R5: Khi sửa phân công, vẫn giữ cấp và thời điểm lần đầu.
- R6: Ghi mốc thực tế bắt đầu xem xét tách khỏi phân công và hoàn tất.

Các mã R1–R6 là quy ước ví dụ. Yêu cầu cụ thể còn cần được quản lý nguồn, phạm vi và tình trạng xác nhận.

## 8. Ma trận truy vết đến nghiệm thu

| Căn cứ/kết quả cần giữ | DMN | BPMN | Yêu cầu | Ca đối chiếu |
|---|---|---|---|---|
| Số tiền hợp lệ trước | Điều kiện đầu vào D-TIER | A2/G1 trước A4 | R1 | 0, âm, thập phân chưa có cấp |
| Đủ chứng từ trước chọn | D-TIER chưa phát ra vai trò khi chưa đủ | A3/G2 trước A4 | R2 | 20 triệu thiếu chứng từ |
| Dưới ngưỡng | Nhánh < 20 triệu | G3 → A5/A7 | R3/R4 | 19.999.999 đồng đủ |
| Từ ngưỡng | Nhánh >= 20 triệu | G3 → A6/A8 | R3/R4 | 20.000.000 đồng đủ |
| Cùng phiên bản | Dữ liệu/căn cứ lần đánh giá | Gửi lại quay về kiểm tra | R3 | Sửa trước phân công và kiểm tra bản mới |
| Giữ lần đầu | Metadata đánh giá và nguồn kết quả | A5/A6 và lần sửa | R5 | Sai cấp rồi sửa |
| Đo chờ đúng | Không đồng nhất thời gian tính với thời gian chờ | Sự kiện phân công/bắt đầu | R6 | Đang chờ, đã bắt đầu thiếu mốc |

Ma trận giúp truy xuôi từ căn cứ đến kiểm chứng và truy ngược từ một phát hiện về lớp bị ảnh hưởng. Không nhất thiết một yêu cầu chỉ có một ca hoặc một activity.

Nghiệm thu “đã gọi DMN” chưa đủ. Cần kết quả nghiệp vụ đúng, đúng thời điểm và tác động đúng.

## 9. Các tiêu chí nghiệm thu quan trọng

1. Với số tiền 0, âm hoặc có phần thập phân, không đi đến chọn cấp; không làm tròn để qua.
2. Với 19.999.999 đồng và đủ chứng từ, vai trò theo quy tắc là trưởng bộ phận, phân công tương ứng.
3. Với 20.000.000 đồng và đủ chứng từ, vai trò là giám đốc, phân công tương ứng.
4. Với 20.000.000 đồng và thiếu chứng từ, đi bổ sung, chưa có cấp được chọn; không tính sẵn giám đốc.
5. Khi bản gửi lại đổi dữ liệu, dùng bản hiện tại sau kiểm tra, không giữ kết quả cấp từ bản cũ không còn phù hợp.
6. Khi có đầu ra không hiểu được hoặc chưa xác nhận được kết quả, không tự tạo cấp mặc định.
7. Khi sửa phân công, dữ liệu đầu vẫn truy được.
8. Có thể phân biệt phân công, bắt đầu và hoàn tất để tính thời gian.

Các tiêu chí trên dựa trên dữ kiện và giả định gửi lại trong bài. Không tự mở quyền sửa sau quyết định hoặc thêm người duyệt thay thế.

## 10. Quản lý phiên bản và thay đổi

### 10.1. Những liên kết cần giữ

Một lần đánh giá nên nối với:

- Mã phiếu và phiên bản đầu vào.
- Kết quả số tiền/chứng từ tương ứng.
- Decision và phiên bản đã dùng.
- Đầu ra đã trả.
- Activity sử dụng.
- Phân công đầu và các lần sửa.
- Người thực tế và kết quả xem xét khi có.

Nếu tương lai đổi quy tắc, cần xác nhận hiệu lực áp dụng theo sự kiện nào và cách xử lý phiếu đang mở. Bài chưa quy định chọn theo ngày gửi, phân công hay đánh giá; không tự chọn “luôn dùng bản mới nhất”.

Trong bài hiện tại, ngưỡng vẫn là 20 triệu.

### 10.2. Loại thay đổi quyết định phạm vi sửa

| Thay đổi giả định | Phần cần xem |
|---|---|
| Chỉ đổi một điều kiện ngưỡng được xác nhận | Logic, phiên bản, ca biên, báo cáo đối chiếu |
| Thêm đầu vào mới | Hợp đồng, nguồn dữ liệu, BPMN tạo dữ liệu, logic |
| Thêm vai trò đầu ra | G3, ánh xạ, phân công, quyền và ca kiểm chứng |
| Chuyển thành nhiều cấp tuần tự | Cấu trúc BPMN và điều kiện kết thúc, không chỉ bảng DMN |
| Đổi tên hiển thị | Hợp đồng có dùng tên đó làm khóa không? |
| Thay cơ chế ghi lịch sử | Khả năng tính sai cấp và tái hiện quá khứ |

Một DRD hoặc bảng không đổi hình thức không chứng minh logic không đổi. Một logic đúng cũng chưa chứng minh mọi nơi gọi đã dùng phiên bản phù hợp.

## 11. Xử lý lỗi và kết quả chưa rõ

| Tình huống | Hành vi cần thiết kế |
|---|---|
| Đầu vào chưa đủ điều kiện | Chưa gọi/phát ra cấp, quay về xử lý đầu vào phù hợp |
| Không truy cập được phần đánh giá | Giữ trạng thái chưa xác định và đầu mối theo thiết kế |
| Đầu ra ngoài hợp đồng | Không tự chọn mặc định; làm rõ |
| Có đầu ra nhưng chưa biết phân công đã tạo chưa | Tra cứu theo định danh trước khi tạo lại |
| Dữ liệu các bản không nhất quán | Làm rõ phiên bản và kết quả kiểm tra |
| Thiếu bằng chứng | Báo thiếu, không tạo lịch sử suy đoán |

Thiết kế bài đề xuất DMN không tự tạo công việc. Dù vậy, khi thử lại hoặc khôi phục vẫn cần liên kết đúng để không tạo nhiều phân công do nơi gọi xử lý lặp.

Một cách làm tạm thời bằng con người, nếu được tổ chức xác nhận, vẫn phải dùng cùng căn cứ và giữ bằng chứng. Không vì thành phần lỗi mà bỏ chứng từ hoặc thay thẩm quyền.

Cần phân biệt lỗi kỹ thuật, đầu vào chưa đạt và kết quả nghiệp vụ không chấp thuận. Chúng không có cùng cách xử lý.

## 12. Gắn chỉ số với đúng sự kiện

### 12.1. Chọn mốc

| Mốc | Ý nghĩa |
|---|---|
| DMN trả kết quả | Đã có vai trò được tính theo một lần đánh giá |
| Phân công/đưa vào hàng đợi | Việc đã đến cấp nhận theo cơ chế đã thống nhất |
| Thực tế bắt đầu xem xét | Người duyệt bắt đầu công đoạn nghiệp vụ |
| Hoàn tất quyết định | Có kết quả xem xét, sau thời gian xử lý |

Ví dụ giả lập:

- DMN trả cấp lúc 08:55.
- Phiếu được phân công lúc 09:00.
- Người duyệt bắt đầu lúc 09:10.
- Quyết định hoàn tất lúc 09:30.

Chờ tại hàng đợi là **10 phút**, không phải 15 phút tính từ 08:55 hoặc 30 phút tính đến hoàn tất.

Việc người dùng mở một thông báo hoặc thấy tên mình trong danh sách chưa luôn bằng bắt đầu xem xét. Sự kiện cần được định nghĩa phù hợp hành vi thực tế.

### 12.2. Công thức thực hành

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ tại lúc liên quan. Sửa cấp không xóa lỗi đầu. Phiếu chưa đủ điều kiện đã phân công là lỗi đầu vào riêng, không đưa vào mẫu số. Mẫu số 0 thì chưa xác định.

Chưa bắt đầu tại chốt báo tuổi hàng đợi, không dùng 0 làm chờ kết thúc. Đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu. Hoàn tất không thay bắt đầu. Chuẩn bị/bổ sung ngoài hàng đợi cần đo riêng.

Ví dụ mẫu độc lập: 5 phiếu đủ điều kiện đã phân công, 1 sai lần đầu rồi sửa → sai cấp 20%. Trong nhóm, 3 phiếu có chờ 10, 20, 30 phút → trung bình 20 phút trên đúng 3; 1 đang chờ tuổi 40 phút và 1 đã bắt đầu thiếu mốc được báo riêng.

Không dùng tỷ lệ khớp giữa đầu ra DMN và phân công để thay tỷ lệ đúng theo căn cứ. Cả hai có thể cùng sai một cách nhất quán.

## 13. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Thiết kế liên kết

Dùng D-TIER và A4:

1. Viết câu hỏi quyết định và phạm vi.
2. Nêu các activity/gateway bắt buộc đứng trước.
3. Lập bảng ánh xạ đầu vào, đơn vị và phiên bản.
4. Nêu đầu ra và nơi sử dụng.
5. Ghi một trường hợp không được tạo cấp.
6. Nêu thông tin liên kết cần lưu để tái hiện.

Không dùng tên cấu hình riêng của một engine nếu chưa có căn cứ.

### Bài 2. Lập ma trận truy vết nhỏ

Chọn ba nội dung:

- Số tiền nguyên dương.
- Đủ chứng từ trước chọn cấp.
- Đúng 20 triệu thuộc giám đốc.

Với mỗi nội dung, ghi nguồn quy tắc, phần DMN, phần BPMN, yêu cầu và ca nghiệm thu. Thêm bằng chứng cần để kết luận thực thi, không chỉ giao diện.

### Bài 3. Chẩn đoán sai lệch

Các ca độc lập:

| Ca | Quan sát |
|---|---|
| X1 | 20 triệu đủ điều kiện; DMN trả trưởng bộ phận; BPMN phân công trưởng bộ phận |
| X2 | 20 triệu đủ điều kiện; DMN trả giám đốc; BPMN tạo việc cho trưởng bộ phận |
| X3 | 20 triệu thiếu chứng từ; đã tính giám đốc trước bổ sung |
| X4 | Bản hiện tại đã đổi số tiền trước phân công nhưng A4 dùng kết quả cũ |
| X5 | Sau sửa cấp, lịch sử chỉ còn cấp mới nhất |
| X6 | DMN đã trả kết quả nhưng chưa rõ việc phân công có được tạo; nơi gọi tạo lại ngay |
| X7 | D-TIER trả một giá trị không hiểu được, G3 mặc định giám đốc |

Với mỗi ca, nêu lớp cần kiểm tra, yêu cầu liên quan và tiêu chí sửa. Giải thích vì sao không gọi tất cả là “DMN tính sai”.

### Bài 4. Kiểm tra phép đo

Dữ kiện:

- DMN trả cấp 08:55.
- Phân công 09:00.
- Bắt đầu 09:10.
- Hoàn tất 09:30.

Yêu cầu:

1. Tính chờ hàng đợi.
2. Nêu vì sao không dùng thời điểm DMN trả hoặc hoàn tất.
3. Với mẫu 5 phiếu đủ điều kiện, 1 sai lần đầu rồi sửa, tính tỷ lệ sai cấp.
4. Nếu có thêm phiếu thiếu chứng từ bị phân công, phân loại thế nào?
5. Nêu cách báo phiếu chưa bắt đầu và phiếu đã bắt đầu nhưng thiếu mốc.

## 14. Tự đối chiếu

### Đối chiếu Bài 1

D-TIER trả cấp của phiếu đã đủ điều kiện. A2/G1 và A3/G2 bảo đảm số tiền hợp lệ trước, chứng từ đủ sau đó rồi mới đến A4.

Đầu vào gồm mã phiếu, lần gửi, số tiền nguyên dương VND và kết quả đủ chứng từ cùng bản. Đầu ra là vai trò cùng định danh đánh giá/phiên bản để liên kết.

G3 sử dụng đầu ra để chọn nhánh; A5/A6 tạo phân công. Phiếu 20 triệu thiếu chứng từ chưa được tạo cấp.

Cần giữ dữ liệu đã dùng, kết quả kiểm tra, mô hình/phiên bản, đầu ra, activity sử dụng, phân công đầu và lịch sử. Chỉ lưu tên vai trò hiện tại không đủ.

### Đối chiếu Bài 2

Số tiền nguyên dương là điều kiện trước D-TIER, nằm ở A2/G1 và yêu cầu R1. Ca 0, âm và thập phân phải chưa được chọn cấp.

Đủ chứng từ là điều kiện gọi/không phát ra vai trò khi chưa đủ, nằm ở A3/G2 và R2. Ca 20 triệu thiếu chứng từ phải bổ sung, chưa có cấp.

Đúng ngưỡng là logic >= 20 triệu trong D-TIER, được G3 đưa đến A6/A8, gắn R3/R4. Ca đủ điều kiện đúng 20 triệu phải trả và phân công giám đốc.

Bằng chứng thực thi gồm đầu vào/phiên bản, thời điểm kết quả kiểm tra, thời điểm chọn, đầu ra và công việc thực tế. Ẩn trường hoặc mô phỏng đúng chưa chứng minh các tác động bên trong.

### Đối chiếu Bài 3

X1 cần kiểm tra logic, dữ liệu thực nhận và phiên bản. Hai thành phần khớp nhau nhưng vẫn trái căn cứ tại đúng ngưỡng.

X2 cần kiểm tra ánh xạ/nơi sử dụng và phân công. Đầu ra DMN đúng, tác động sai.

X3 cần kiểm tra điều kiện gọi, logic bảo vệ và mọi nơi tạo kết quả. Chưa đủ chứng từ thì chưa chọn cấp.

X4 cần kiểm tra dữ liệu/phiên bản và cách đánh giá lại. Quy tắc có thể đúng nhưng dùng bản cũ.

X5 cần sửa lưu/truy xuất lịch sử để giữ lần đầu. Không dùng cấp cuối thay lần đầu khi tính sai cấp.

X6 cần tra cứu theo định danh và thiết kế khôi phục, tránh tạo nhiều công việc. Không phải chỉ lỗi nội dung quyết định.

X7 cần xử lý đầu ra ngoài hợp đồng, không tự chọn mặc định. Vai trò cao hơn không tự là lựa chọn an toàn hoặc được phép.

Các ca nằm ở nội dung, dữ liệu, thời điểm, hợp đồng sử dụng, tác động và truy vết. Tiêu chí sửa phải nhắm đúng lớp rồi kiểm tra các điều kiện liên quan.

### Đối chiếu Bài 4

Chờ là **09:10 − 09:00 = 10 phút**. DMN trả cấp trước khi việc được đưa vào hàng đợi; hoàn tất bao gồm thời gian xem xét. Cả hai không thay các mốc chờ đã định nghĩa.

Tỷ lệ sai cấp là **1/5 = 20%**. Sửa sau đó không xóa lỗi đầu.

Phiếu thiếu chứng từ bị phân công là lỗi kiểm soát đầu vào riêng, không đưa vào tử số/mẫu số sai cấp theo định nghĩa. Cần theo dõi nó để chỉ số sai cấp không che lỗi khác.

Chưa bắt đầu báo tuổi hàng đợi tại chốt, chưa có khoảng chờ kết thúc. Đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu; không gán 0 hoặc dùng hoàn tất thay thế.

## 15. Hoàn thiện bộ liên kết có thể kiểm chứng

Hồ sơ BA nên cho người đọc đi từ quy tắc đến decision, activity, dữ liệu, đầu ra, nhánh và tiêu chí nghiệm thu. Mã liên kết cần đủ ổn định để cập nhật khi thay đổi; nguồn và phạm vi cần rõ để không áp dụng nhầm.

Khi kiểm chứng, tách logic quyết định, cách gọi và hành vi sử dụng. Một mô hình đúng trên giấy chưa chứng minh thực thi đúng; một liên kết kỹ thuật chạy được chưa chứng minh kết quả đúng nghiệp vụ.

Sự nhất quán giữa DMN, BPMN và yêu cầu được thể hiện qua dữ liệu và hành vi có thể đối chiếu. Nhờ đó, nhóm biết phải triển khai gì, kiểm tra gì và tìm ở đâu khi kết quả không như mong đợi.
