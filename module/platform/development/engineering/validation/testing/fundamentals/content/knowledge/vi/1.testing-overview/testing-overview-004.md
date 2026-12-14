# Các mục tiêu của kiểm thử trong phát triển và vận hành

**Chương:** Bức tranh kiểm thử  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao kiểm thử phần mềm không chỉ nhằm tìm lỗi mà còn cung cấp thông tin để quản lý chất lượng và ra quyết định.
2. Phân biệt các mục tiêu phát hiện khiếm khuyết, phòng ngừa khiếm khuyết, **verification** (xác minh), **validation** (xác nhận giá trị sử dụng) và giảm rủi ro.
3. Liên hệ mục tiêu kiểm thử với từng giai đoạn phát triển, phát hành và vận hành phần mềm.
4. Chuyển một rủi ro sản phẩm thành mục tiêu kiểm thử, trường hợp kiểm thử, dữ liệu, bằng chứng và tiêu chí đánh giá cụ thể.
5. Nhận ra giới hạn của kết quả kiểm thử, tỷ lệ kiểm thử thành công và các chỉ số bao phủ khi quyết định phát hành.

## 1. Kiểm thử cần tạo ra kết quả gì?

Hãy tưởng tượng một nhóm sắp phát hành chức năng thanh toán. Họ đã chạy 500 test case và tất cả đều đạt. Con số đó hữu ích, nhưng người chịu trách nhiệm phát hành vẫn cần biết:

- Có kiểm tra được trường hợp thanh toán hai lần do người dùng bấm nút liên tục không?
- Tổng tiền có đúng ở ngưỡng áp dụng mã giảm giá không?
- Khi cổng thanh toán chậm hoặc ngắt kết nối, đơn hàng ở trạng thái nào?
- Những rủi ro nghiêm trọng nào còn chưa được kiểm tra hoặc chưa xử lý?
- Sau khi phát hành, nhóm phát hiện thế nào nếu giao dịch thực tế bắt đầu thất bại?

Như vậy, **mục tiêu của kiểm thử là tạo ra bằng chứng có giá trị về chất lượng và rủi ro của sản phẩm để con người có thể cải thiện sản phẩm, lựa chọn hành động và ra quyết định phù hợp**. Việc tìm thấy defect là một phần quan trọng của mục tiêu đó, nhưng không phải toàn bộ.

Kiểm thử là quá trình đánh giá sản phẩm hoặc các tạo phẩm liên quan (yêu cầu, thiết kế, mã nguồn, API, tài liệu, cấu hình...) bằng hoạt động **tĩnh** như rà soát và hoạt động **động** như chạy chương trình. Kết quả có thể là một defect được phát hiện, một yêu cầu được làm rõ, một rủi ro được lượng hóa hoặc một cơ sở hợp lý để chấp nhận phát hành.

> **Giới hạn nền tảng:** Kiểm thử có thể chỉ ra sự hiện diện của khiếm khuyết, nhưng không thể chứng minh rằng phần mềm hoàn toàn không còn khiếm khuyết. Không tìm thấy lỗi chỉ có ý nghĩa trong phạm vi dữ liệu, môi trường, điều kiện và kỹ thuật đã thực sự kiểm tra.

## 2. Sáu nhóm mục tiêu cốt lõi

### 2.1. Phát hiện khiếm khuyết trước khi chúng gây tác động lớn

Một chuỗi nguyên nhân phổ biến trong phần mềm là:

| Khái niệm | Bản chất | Ví dụ với mã giảm giá |
|---|---|---|
| **Error** (sai sót của con người) | Hành động hoặc suy luận sai khi phân tích, thiết kế, lập trình hoặc vận hành | Lập trình viên hiểu nhầm điều kiện "từ 200.000 đồng" thành "lớn hơn 200.000 đồng". |
| **Defect** (khiếm khuyết trong tạo phẩm) | Sai lệch được đưa vào yêu cầu, thiết kế, mã nguồn hoặc cấu hình | Mã dùng điều kiện số tiền **> 200.000** thay vì **>= 200.000**. |
| **Failure** (hành vi sai quan sát được) | Hệ thống không thực hiện đúng hành vi mong đợi khi hoạt động trong điều kiện cụ thể | Khách có giỏ hàng đúng 200.000 đồng nhưng không được giảm giá. |

Một defect không phải lúc nào cũng tạo ra failure: nó chỉ biểu hiện khi điều kiện kích hoạt xảy ra. Ngược lại, một failure có thể do nhiều defect tương tác hoặc do môi trường và cấu hình. Bởi vậy, kiểm thử cần chủ động chọn điều kiện có khả năng phơi bày khiếm khuyết, đặc biệt ở **giá trị biên, luồng thất bại, trạng thái chuyển tiếp và điểm tích hợp**.

Phát hiện sớm cho phép nhóm sửa vấn đề khi hậu quả thường còn nhỏ: một quy tắc không rõ có thể được chỉnh ở giai đoạn phân tích thay vì đợi đến lúc khách hàng đã bị tính tiền sai. Tuy nhiên, **tìm được càng nhiều defect không đồng nghĩa sản phẩm càng kém chất lượng**; số defect còn phụ thuộc quy mô sản phẩm, độ sâu kiểm thử và khả năng phát hiện của nhóm.

### 2.2. Xác minh yêu cầu và xác nhận nhu cầu sử dụng

Hai mục tiêu thường đi cùng nhau nhưng trả lời các câu hỏi khác nhau:

| Góc nhìn | Câu hỏi cần trả lời | Ví dụ | Bằng chứng có thể dùng |
|---|---|---|---|
| **Verification — xác minh** | Sản phẩm có tuân theo yêu cầu, thiết kế và tiêu chuẩn đã thống nhất không? | Hệ thống giảm đúng 10% khi đơn hàng đủ điều kiện theo đặc tả. | Kết quả đối chiếu quy tắc nghiệp vụ, review thiết kế, unit/integration test, acceptance test dựa trên tiêu chí đã ghi. |
| **Validation — xác nhận** | Sản phẩm có giải quyết đúng nhu cầu người dùng trong bối cảnh thực tế không? | Người mua có hiểu vì sao mã không hợp lệ và có hoàn tất thanh toán dễ dàng không? | Thử nghiệm với người dùng, đánh giá luồng sử dụng, phản hồi thực tế, kiểm thử chấp nhận theo kịch bản kinh doanh. |

Ví dụ, một trang thanh toán có thể **đúng đặc tả kỹ thuật** nhưng vẫn gây nhầm lẫn khi chỉ hiện thông báo "Error 42" lúc mã giảm giá hết hạn. Verification có thể thành công trong khi validation cho thấy trải nghiệm chưa đạt.

Ngược lại, phản hồi người dùng tích cực cũng không thay cho việc xác minh các quy tắc tính tiền và kiểm soát an toàn. Một chiến lược chất lượng hợp lý cần cả hai loại bằng chứng.

### 2.3. Giảm rủi ro cho người dùng, doanh nghiệp và hệ thống

Kiểm thử tập trung vào rủi ro vì thời gian, thiết bị, dữ liệu và nhân lực luôn hữu hạn. Hai yếu tố thường được xem xét là:

- **Khả năng xảy ra:** Điều kiện gây lỗi có phổ biến không, hệ thống có phức tạp hoặc hay thay đổi không, từng xảy ra sự cố tương tự chưa?
- **Mức độ tác động:** Nếu failure xuất hiện, người dùng có mất tiền, mất dữ liệu, không truy cập được dịch vụ hoặc chịu ảnh hưởng pháp lý/uy tín không?

Một cách xếp hạng đơn giản là **điểm rủi ro = điểm khả năng xảy ra × điểm tác động** (chẳng hạn mỗi yếu tố chấm từ 1 đến 3). Đây chỉ là mô hình minh họa để trao đổi ưu tiên, không phải thước đo xác suất chính xác.

| Rủi ro | Khả năng | Tác động | Điểm minh họa | Ưu tiên kiểm thử |
|---|---:|---:|---:|---|
| Khách bị thu tiền hai lần khi gửi lại yêu cầu thanh toán | 2 | 3 | 6 | Cao: kiểm tra lặp yêu cầu, timeout, idempotency và trạng thái giao dịch. |
| Mã giảm giá sai tại ngưỡng tối thiểu | 2 | 2 | 4 | Trung bình–cao: kiểm tra giá trị ngay dưới, đúng và trên ngưỡng. |
| Biểu tượng phụ bị lệch vài pixel ở màn hình hiếm gặp | 1 | 1 | 1 | Thấp hơn nếu không ảnh hưởng khả năng sử dụng hoặc tiếp cận. |

**Mục tiêu không phải là xóa mọi rủi ro.** Mục tiêu là tìm, giảm và thông tin hóa những rủi ro quan trọng; phần rủi ro còn lại phải được người có trách nhiệm hiểu và chấp nhận một cách có căn cứ. Khi tác động lớn, nhóm có thể cần biện pháp bổ sung ngoài kiểm thử như giới hạn giao dịch, rollback, giám sát và xử lý khiếu nại.

### 2.4. Ngăn ngừa khiếm khuyết và cải thiện cách làm việc

Kiểm thử còn giúp phòng ngừa defect ngay cả khi chưa chạy chương trình. Ví dụ:

- Review yêu cầu phát hiện thiếu quy định cách làm tròn tiền hoặc cách xử lý mã giảm giá kết hợp.
- Review thiết kế phát hiện một dịch vụ có thể ghi nhận thanh toán thành công nhưng không cập nhật trạng thái đơn hàng.
- Phân tích một lỗi lặp lại chỉ ra nhóm thiếu kiểm thử tại giá trị biên; từ đó bổ sung checklist và dữ liệu kiểm thử dùng chung.
- Phối hợp sớm giữa lập trình viên, kiểm thử viên, người phân tích nghiệp vụ và vận hành làm rõ tiêu chí chấp nhận trước khi viết mã.

Khi defect được phát hiện, việc **debug** tìm nguyên nhân và sửa mã thường do người phát triển thực hiện; hoạt động **retest** xác minh bản sửa và **regression testing** kiểm tra tác động ngoài dự kiến. Các hoạt động này có liên quan nhưng không nên đánh đồng thành một bước "đã tìm được lỗi nên đã giải quyết xong".

### 2.5. Cung cấp thông tin để quyết định phát hành và vận hành

Người ra quyết định cần biết hệ thống **đã được kiểm tra những gì, kết quả ra sao và còn thiếu bằng chứng ở đâu**. Một báo cáo kiểm thử có ích phải thể hiện được:

- Các yêu cầu, luồng nghiệp vụ và rủi ro trọng yếu đã được bao phủ.
- Các bài kiểm thử đạt, không đạt, bị chặn hoặc chưa chạy; lý do và mức độ ảnh hưởng.
- Defect còn mở, mức nghiêm trọng, khả năng khắc phục hoặc biện pháp giảm tác động.
- Giới hạn của môi trường, dữ liệu, giả lập dịch vụ bên ngoài và tải đã áp dụng.
- Khuyến nghị cho quyết định tiếp theo: sửa, kiểm thử bổ sung, phát hành có kiểm soát, hoãn phát hành hoặc chấp nhận rủi ro.

**Kiểm thử cung cấp thông tin cho quyết định; quyền quyết định phát hành thuộc về vai trò được giao trách nhiệm**. Một bộ kiểm thử đạt hết không tự động có nghĩa mọi rủi ro đã được giải quyết.

### 2.6. Bảo vệ chất lượng phi chức năng và ngăn lỗi tái diễn

Một sản phẩm có thể cho kết quả nghiệp vụ đúng nhưng vẫn không phục vụ tốt người dùng. Vì vậy, mục tiêu còn bao gồm những đặc tính chất lượng như:

| Đặc tính | Mục tiêu cần làm rõ | Ví dụ bằng chứng |
|---|---|---|
| Hiệu năng | Thời gian đáp ứng và khả năng chịu tải có phù hợp nhu cầu không? | Thời gian phản hồi p95 trong mô hình tải đã thống nhất, tỷ lệ timeout. |
| Tin cậy và khả năng phục hồi | Khi phụ thuộc bên ngoài lỗi, hệ thống có giữ dữ liệu/trạng thái nhất quán và phục hồi được không? | Kết quả thử mất kết nối, retry, failover, phục hồi sau sự cố. |
| An toàn thông tin và quyền riêng tư | Dữ liệu và thao tác nhạy cảm có được kiểm soát đúng không? | Kết quả kiểm tra phân quyền, đầu vào không hợp lệ, xử lý dữ liệu nhạy cảm. |
| Khả năng sử dụng và tiếp cận | Người dùng có thể hiểu, thao tác và hoàn tất tác vụ với điều kiện sử dụng khác nhau không? | Kiểm tra luồng chính, bàn phím, trình đọc màn hình và phản hồi người dùng. |
| Khả năng tương thích | Hệ thống có hoạt động trong trình duyệt, thiết bị và phiên bản được hỗ trợ không? | Ma trận thiết bị/trình duyệt và kết quả thực thi tương ứng. |
| Ổn định sau thay đổi | Chức năng đang hoạt động có bị phá vỡ bởi bản sửa hoặc tính năng mới không? | Bộ regression test ưu tiên theo tác động thay đổi. |

Không nhất thiết phải dùng mọi loại kiểm thử cho mọi tính năng. **Mục tiêu chất lượng và mức rủi ro** quyết định nên chọn kiểm thử chức năng hay phi chức năng, thủ công hay tự động, ở cấp unit, integration, system hoặc acceptance.

## 3. Mục tiêu kiểm thử thay đổi theo vòng đời sản phẩm

Kiểm thử có giá trị từ lúc hình thành yêu cầu đến khi dịch vụ đang phục vụ người dùng. Mục tiêu ở mỗi giai đoạn không hoàn toàn giống nhau:

| Giai đoạn | Mục tiêu chính | Hoạt động phù hợp | Bằng chứng hoặc đầu ra |
|---|---|---|---|
| Phân tích yêu cầu | Phát hiện mâu thuẫn, thiếu sót và xác định điều kiện chấp nhận | Review yêu cầu, ví dụ nghiệp vụ, phân tích giá trị biên và rủi ro | Yêu cầu rõ ràng, tiêu chí chấp nhận, danh sách câu hỏi/rủi ro |
| Thiết kế | Đánh giá sự phù hợp của luồng dữ liệu, tích hợp và cách xử lý sự cố | Review kiến trúc, thiết kế test, phân tích trạng thái và interface | Kịch bản tích hợp, điểm cần quan sát, chiến lược dữ liệu/môi trường |
| Lập trình | Phát hiện sai lệch tại đơn vị mã và hợp đồng giữa các thành phần | Unit test, component test, kiểm tra tĩnh, integration test | Kết quả chạy kiểm thử và defect tái hiện được |
| Kiểm thử hệ thống và trước phát hành | Đánh giá luồng đầu–cuối, yêu cầu phi chức năng và rủi ro còn lại | System test, acceptance test, regression, bảo mật, hiệu năng | Báo cáo chất lượng, phạm vi kiểm thử, defect và tiêu chí phát hành |
| Triển khai và vận hành | Phát hiện sai lệch do cấu hình, tải thực, dữ liệu và hạ tầng; giảm thời gian ảnh hưởng | Smoke test sau triển khai, synthetic check an toàn, canary, giám sát và phân tích sự cố | Chỉ số dịch vụ, cảnh báo, tỷ lệ lỗi, dữ liệu hỗ trợ rollback/cải tiến |

**Shift-left** là đưa hoạt động đánh giá và phản hồi về sớm trong quá trình phát triển, ví dụ review yêu cầu trước khi lập trình. **Shift-right** là tiếp tục thu thập bằng chứng trong điều kiện triển khai/vận hành thực tế, ví dụ theo dõi tỷ lệ giao dịch thất bại sau phát hành. Hai cách tiếp cận bổ trợ cho nhau.

Giám sát sản xuất **không thể thay thế** kiểm thử trước phát hành: lỗi tính tiền hiếm gặp có thể đã ảnh hưởng khách hàng trước khi cảnh báo xuất hiện. Tương tự, kiểm thử trong môi trường thử nghiệm **không đảm bảo** hệ thống sẽ luôn ổn định ở môi trường thật. Với production, ưu tiên quan sát thụ động hoặc phép thử tổng hợp được kiểm soát, dùng tài khoản thử và tránh giao dịch thật gây tác động.

~~~mermaid
flowchart LR
    A["Yêu cầu và nhu cầu người dùng"] --> B["Xác định rủi ro, mục tiêu chất lượng"]
    B --> C["Thiết kế điều kiện và test case"]
    C --> D["Thực thi và thu thập bằng chứng"]
    D --> E["Sửa defect hoặc chấp nhận rủi ro"]
    E --> F["Quyết định phát hành có căn cứ"]
    F --> G["Giám sát vận hành và học từ sự cố"]
    G --> B
~~~

Vòng phản hồi này cho thấy kiểm thử không kết thúc ở một báo cáo "PASS": quan sát từ vận hành trở thành đầu vào để cập nhật rủi ro, yêu cầu và bộ kiểm thử ở các vòng phát triển sau.

## 4. Từ mục tiêu chất lượng đến một kế hoạch kiểm thử có thể thực hiện

Mục tiêu như "phần mềm phải tốt" hoặc "kiểm tra kỹ chức năng thanh toán" quá chung chung. Một mục tiêu hữu ích cần trả lời: **bảo vệ điều gì, khỏi rủi ro nào, trong điều kiện nào và dựa trên bằng chứng nào để đánh giá?**

### Bước 1. Nêu hành vi và tác động cần bảo vệ

Ví dụ: "Ngăn khách hàng bị thu tiền hai lần khi gửi lại yêu cầu thanh toán vì mạng chậm". Đây là mục tiêu gắn với rủi ro và tác động cụ thể, khác với câu "kiểm thử API thanh toán".

### Bước 2. Xác định phạm vi và phương pháp phù hợp

Chọn **cấp độ kiểm thử** dựa trên nơi rủi ro có thể xuất hiện:

- **Unit:** Kiểm tra riêng logic tính tiền, áp dụng ngưỡng, quy tắc giới hạn giảm giá.
- **Integration:** Kiểm tra hợp đồng giữa dịch vụ đơn hàng, thanh toán và cơ chế lưu trạng thái khi retry.
- **System/end-to-end:** Kiểm tra hành trình mua hàng hoàn chỉnh từ nhập mã đến kết quả thanh toán.
- **Acceptance:** Xác nhận luồng và thông báo đáp ứng mục đích kinh doanh và người dùng.

Kiểm thử thủ công hữu ích khi cần quan sát tính dễ hiểu, luồng còn thay đổi hoặc vấn đề khó diễn tả bằng một phép so sánh. Kiểm thử tự động hữu ích cho quy tắc ổn định, cần chạy lặp lại, có đầu ra kiểm chứng được. **Chọn công cụ theo mục tiêu**, không xem tỷ lệ tự động hóa cao là đích đến tự thân.

### Bước 3. Xác định điều kiện, dữ liệu, môi trường và kết quả mong đợi

Trường hợp kiểm thử tốt cần đủ thông tin để người khác tái hiện: điều kiện trước, dữ liệu đầu vào, các bước, kết quả mong đợi, môi trường/phiên bản và cách quan sát kết quả. Kết quả mong đợi phải dựa trên một **test oracle** rõ ràng (đặc tả, quy tắc nghiệp vụ đã xác nhận, thiết kế hợp đồng hoặc nguồn đáng tin cậy), không dựa vào chính kết quả chương trình đang kiểm thử.

Dữ liệu nên gồm trường hợp hợp lệ, không hợp lệ, giá trị biên, trùng lặp và các trạng thái lỗi có liên quan. Môi trường cần ghi rõ phiên bản ứng dụng, cấu hình, dữ liệu nền, phụ thuộc bên ngoài và khác biệt so với production. Dùng môi trường sandbox khi mô phỏng thanh toán, tránh sử dụng thẻ hoặc thông tin khách hàng thật trong test log.

### Bước 4. Quy định bằng chứng, giới hạn và cách ra quyết định

Trước khi chạy, thống nhất dấu hiệu nào đủ để xem mục tiêu đạt: kết quả assertion, trạng thái giao dịch trong cơ sở dữ liệu, log không chứa dữ liệu nhạy cảm, thời gian phản hồi, hoặc xác nhận của người dùng. Ghi cả kết quả bị chặn và phạm vi chưa thực hiện.

**Điều kiện hoàn tất kiểm thử** có thể gồm: luồng rủi ro cao đã chạy và đạt; defect nghiêm trọng được sửa và retest; trường hợp không kiểm tra được được liệt kê cùng lý do; mức rủi ro còn lại được xem xét. Các ngưỡng cụ thể phải do nhóm và bên liên quan thống nhất theo bối cảnh, không có một tỷ lệ PASS hoặc coverage phổ quát cho mọi dự án.

## 5. Ví dụ xuyên suốt: kiểm thử mã giảm giá ở trang thanh toán

**Bối cảnh giả định:** Cửa hàng có mã **GIAM10**, giảm 10% trên tiền hàng khi tổng tiền hàng **từ 200.000 đồng trở lên**, giảm tối đa **50.000 đồng**. Phí giao hàng cố định **20.000 đồng**, không thuộc cơ sở tính giảm giá. Để đơn giản, ví dụ không xét thuế và các khuyến mãi khác.

Theo quy tắc đã được xác nhận:

~~~text
Nếu tiền hàng >= 200.000:
    tiền giảm = min(tiền hàng × 10%, 50.000)
Ngược lại:
    tiền giảm = 0

Tổng cần thanh toán = tiền hàng - tiền giảm + 20.000
~~~

### 5.1. Gắn mục tiêu với trường hợp kiểm thử

| Mục tiêu | Dữ liệu/điều kiện | Kết quả mong đợi | Mức độ ưu tiên |
|---|---|---|---|
| Phát hiện sai điều kiện áp dụng mã | Tiền hàng **199.999đ**, nhập GIAM10 | Không giảm; tổng thanh toán **219.999đ** | Cao: sát dưới ngưỡng |
| Xác minh đúng ngưỡng tối thiểu | Tiền hàng **200.000đ**, nhập GIAM10 | Giảm **20.000đ**; tổng thanh toán **200.000đ** | Cao: đúng giá trị biên |
| Xác minh giới hạn giảm tối đa | Tiền hàng **600.000đ**, nhập GIAM10 | Chỉ giảm **50.000đ**; tổng thanh toán **570.000đ** | Cao: tránh sai doanh thu |
| Xác minh hành vi khi mã không hợp lệ | Nhập mã không tồn tại | Không giảm; thông báo rõ nguyên nhân, không thay đổi giá bất thường | Trung bình–cao |
| Giảm rủi ro gửi thanh toán lặp | Cùng mã yêu cầu thanh toán gửi lại khi mạng timeout | Không thu tiền hai lần; trạng thái đơn nhất quán theo hợp đồng tích hợp | Rất cao |
| Xác nhận tính dễ hiểu với người mua | Mã không đủ điều kiện trên thiết bị di động | Người dùng hiểu điều kiện, thấy tổng tiền rõ ràng và biết cách sửa | Theo rủi ro trải nghiệm |

Mỗi hàng liên kết một mục tiêu với **dữ liệu kích hoạt** và **bằng chứng quan sát**. Khi xây dựng test suite thực tế, cần bổ sung mã test case, điều kiện trước, các bước thao tác, phiên bản, kết quả thực tế và người thực hiện.

Một kịch bản có thể viết ở dạng Given–When–Then:

~~~gherkin
Scenario: Áp dụng mã giảm giá ở đúng ngưỡng tối thiểu
  Given giỏ hàng có tiền hàng là 200000 đồng
    And phí giao hàng là 20000 đồng
  When người mua nhập mã "GIAM10" và áp dụng
  Then tiền giảm hiển thị là 20000 đồng
    And tổng cần thanh toán là 200000 đồng
~~~

Lưu ý: test case cần cả bước quan sát **dữ liệu phía hệ thống** nếu giá trị hiển thị có thể khác giá trị thực sự được ghi vào đơn hàng hoặc chuyển sang cổng thanh toán.

### 5.2. Phát hiện defect và ghi nhận bằng chứng

Giả sử test case ở đúng ngưỡng thất bại: trang thanh toán hiện **220.000đ** thay vì **200.000đ**. Kiểm tra cho thấy điều kiện mã nguồn là **> 200.000**, bỏ sót giá trị đúng ngưỡng. Một báo cáo defect có thể ghi:

| Trường | Nội dung minh họa |
|---|---|
| Tiêu đề | GIAM10 không áp dụng khi tiền hàng đúng 200.000đ |
| Môi trường | Staging; phiên bản build được ghi cụ thể trong hệ thống quản lý lỗi |
| Điều kiện trước | Giỏ có tiền hàng 200.000đ; phí giao hàng 20.000đ; mã còn hiệu lực |
| Bước tái hiện | Mở giỏ hàng → tới thanh toán → nhập GIAM10 → chọn Áp dụng |
| Mong đợi | Giảm 20.000đ, tổng 200.000đ |
| Thực tế | Giảm 0đ, tổng 220.000đ |
| Bằng chứng | Kết quả test, ảnh chụp đã che dữ liệu nhạy cảm và log/correlation ID cần thiết |
| Tác động | Khách đủ điều kiện không được hưởng ưu đãi; cần đánh giá phạm vi và mức ưu tiên sửa |

**Severity** mô tả mức nghiêm trọng của tác động; **priority** mô tả độ khẩn cấp cần xử lý. Chúng có liên quan nhưng không phải cùng một chỉ số. Sau khi sửa, thực hiện **retest** tình huống 200.000đ và **regression** các trường hợp 199.999đ, 600.000đ cùng những luồng tính tiền có thể bị ảnh hưởng.

### 5.3. Từ kiểm thử trước phát hành đến quan sát sau phát hành

Trước phát hành, nhóm xác minh quy tắc giảm giá, kiểm tra các giá trị biên, tích hợp cổng thanh toán bằng sandbox và thử luồng bất thường như retry hoặc timeout. Nếu có yêu cầu hiệu năng, phải thống nhất tải thử và ngưỡng đo; ví dụ "p95 thời gian tính tổng tiền không vượt quá ngưỡng đã phê duyệt dưới cấu hình tải đã ghi", thay vì tuyên bố chung chung "trang phải nhanh".

Sau phát hành, nhóm theo dõi tỷ lệ thanh toán lỗi, lỗi tính tổng tiền, độ trễ giao dịch và chênh lệch trạng thái giữa đơn hàng với cổng thanh toán. Có thể triển khai theo tỷ lệ người dùng nhỏ trước (canary) và thiết lập ngưỡng cảnh báo/rollback do nhóm vận hành chấp thuận. Các phép thử tổng hợp trên production phải dùng giao dịch an toàn, được kiểm soát; việc giám sát không tự động chứng minh từng quy tắc nghiệp vụ đều đúng.

Trong ví dụ này, mục tiêu xuyên suốt là **ngăn sai tiền, phát hiện sớm sai lệch và hạn chế thiệt hại nếu sự cố vẫn xảy ra**. Các hoạt động test, review, quan sát và ứng phó đều phục vụ mục tiêu chung đó.

## 6. Đánh giá kết quả: thế nào là "đã kiểm thử đủ"?

Không có một con số duy nhất trả lời câu hỏi này. Một bộ kiểm thử tốt cần thể hiện rõ **phạm vi theo rủi ro, tính tin cậy của bằng chứng và phần chưa biết**.

### 6.1. Các chỉ số có thể giúp đánh giá

| Chỉ số | Cho biết điều gì | Không được suy diễn thành điều gì |
|---|---|---|
| Test pass rate | Tỷ lệ test đã chạy đạt kết quả mong đợi | 100% PASS không có nghĩa không còn lỗi hoặc đã kiểm tra mọi rủi ro |
| Requirements coverage | Mức độ yêu cầu được liên kết với trường hợp kiểm thử | Có liên kết không đảm bảo test đủ sâu hay yêu cầu đã đúng nhu cầu |
| Code coverage (statement/branch) | Phần mã hoặc nhánh được thực thi bởi bộ test | Mã đã chạy không có nghĩa đã được kiểm chứng đúng |
| Risk coverage | Mức độ các rủi ro quan trọng có test và bằng chứng tương ứng | Một tỷ lệ cao không thay thế đánh giá chất lượng test hoặc rủi ro còn lại |
| Defect theo mức nghiêm trọng | Tình trạng vấn đề được phát hiện và xử lý | Ít defect không tự động có nghĩa hệ thống chất lượng cao |
| Chỉ số sản xuất | Tỷ lệ lỗi thực tế, độ trễ, ảnh hưởng người dùng sau triển khai | Số liệu ổn định trong vài giờ không chứng minh độ tin cậy lâu dài |

Các chỉ số chỉ có ý nghĩa khi biết **mẫu số**, phạm vi, thời điểm thu thập, điều kiện thử và cách đo. Ví dụ "90% code coverage" vẫn có thể bỏ sót quy tắc thu tiền hai lần nếu không có assertion tương ứng. Ngược lại, một test end-to-end quan trọng có thể bảo vệ rủi ro cao dù đóng góp rất nhỏ vào số phần trăm dòng mã được chạy.

### 6.2. Tiêu chí ra quyết định có thể kiểm tra được

Với chức năng thanh toán minh họa, nhóm có thể thống nhất trước phát hành:

1. Các tình huống sai tiền, thanh toán lặp và xử lý timeout có kết quả kiểm thử đáng tin cậy trong môi trường phù hợp.
2. Không có defect mức chặn phát hành chưa được xử lý; defect còn lại được đánh giá tác động, có chủ sở hữu và quyết định chấp nhận rủi ro rõ ràng.
3. Các thay đổi đã được retest và regression theo phạm vi ảnh hưởng; trường hợp bị chặn/chưa chạy được báo cáo minh bạch.
4. Có cách theo dõi giao dịch lỗi, người chịu trách nhiệm tiếp nhận cảnh báo và phương án giảm tác động nếu sự cố xuất hiện sau triển khai.

Đây là **tiêu chí minh họa**, cần điều chỉnh theo sản phẩm, đối tượng người dùng, yêu cầu chất lượng và mức rủi ro được chấp nhận. Một nhóm có thể chọn trì hoãn phát hành khi thiếu bằng chứng về an toàn giao dịch dù tổng số test thành công rất cao.

## 7. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| "Kiểm thử chủ yếu để chứng minh chương trình không lỗi." | Kiểm thử phát hiện sai lệch và tạo bằng chứng về phạm vi đã đánh giá; không chứng minh sự vắng mặt tuyệt đối của defect. |
| "Chạy càng nhiều test case thì càng an toàn." | Số lượng test có thể trùng lặp. Cần ưu tiên chất lượng test, điều kiện biên, tác động và rủi ro quan trọng. |
| "Tất cả test đều PASS nên có thể phát hành ngay." | Phải xét test chưa chạy, giới hạn môi trường, defect còn mở, mức độ bao phủ rủi ro và tiêu chí phát hành. |
| "Automation thay hoàn toàn kiểm thử thủ công." | Tự động hóa giúp lặp lại và phản hồi nhanh; đánh giá trải nghiệm, khám phá rủi ro mới và xây test oracle vẫn cần tư duy con người. |
| "Test trong production là đủ vì đó là môi trường thật." | Production bổ sung bằng chứng vận hành nhưng không phải nơi để thử vô kiểm soát các kịch bản gây mất tiền, dữ liệu hoặc gián đoạn dịch vụ. |
| "Không tìm thấy bug nghĩa là người kiểm thử làm kém." | Giá trị của kiểm thử còn nằm ở phòng ngừa vấn đề, làm rõ yêu cầu, chứng minh phạm vi và giúp ra quyết định dựa trên rủi ro. |

## 8. Bài tập vận dụng

**Tình huống:** Một ứng dụng đặt lịch khám cho phép người dùng chọn bác sĩ, ngày và khung giờ. Hai người cùng gửi yêu cầu đặt khung **09:00–09:30** gần như đồng thời. Yêu cầu nghiệp vụ nói rằng một bác sĩ không được có hai lịch hẹn trùng thời gian.

Hãy thực hiện các nhiệm vụ:

1. Viết **một mục tiêu kiểm thử** cụ thể theo cấu trúc "bảo vệ điều gì — khỏi rủi ro nào — bằng chứng mong đợi".
2. Chọn cấp độ và loại kiểm thử chính; giải thích vì sao chỉ thử giao diện thủ công một lần là chưa đủ.
3. Nêu dữ liệu, điều kiện trước, bước tác động đồng thời và kết quả mong đợi.
4. Nêu một chỉ số theo dõi sau phát hành và một giới hạn của bằng chứng thu được.

**Gợi ý đáp án:**

- **Mục tiêu:** Ngăn đặt trùng lịch cho cùng bác sĩ và khung giờ khi có yêu cầu cạnh tranh; có bằng chứng rằng tối đa một giao dịch tạo lịch thành công.
- **Cách kiểm thử:** Integration test tại dịch vụ đặt lịch và cơ sở dữ liệu với hai yêu cầu đồng thời; system test kiểm tra thông báo phù hợp khi một yêu cầu bị từ chối. Có thể tự động hóa tình huống đồng thời để lặp lại ở nhiều lần chạy và tải khác nhau.
- **Dữ liệu/kết quả:** Dùng bác sĩ thử nghiệm, ngày giờ trống, hai tài khoản thử. Cho hai yêu cầu cùng đặt một slot và kiểm tra **số bản ghi lịch hợp lệ tối đa bằng 1**, một phản hồi thành công và phản hồi còn lại báo hết chỗ/được xử lý theo hợp đồng. Đồng thời kiểm tra giao diện không báo thành công sai.
- **Vận hành:** Giám sát số lần phát hiện lịch trùng hoặc lỗi ràng buộc dữ liệu. Việc test đạt dưới một số mức đồng thời không bảo đảm hành vi đúng với mọi tải, mọi cấu hình hạ tầng hoặc mọi trường hợp mất kết nối.

## 9. Tự kiểm tra kiến thức

**Câu 1.** Một ứng dụng trả kết quả đúng đặc tả nhưng người dùng không hiểu cách hoàn thành nhiệm vụ. Nhóm đang thiếu mục tiêu nào?  
**Đáp án:** Validation; cần kiểm tra sản phẩm có phù hợp nhu cầu và ngữ cảnh sử dụng hay không.

**Câu 2.** Review yêu cầu phát hiện thiếu quy định cho trường hợp người dùng bấm thanh toán hai lần. Đây có phải giá trị của hoạt động kiểm thử không?  
**Đáp án:** Có. Đánh giá tĩnh và phản hồi sớm giúp phòng ngừa defect trước khi chúng đi vào mã và gây failure.

**Câu 3.** Bộ test có 100% PASS và 95% statement coverage. Có đủ cơ sở tuyên bố không còn rủi ro nghiêm trọng không?  
**Đáp án:** Không. Cần xem các rủi ro quan trọng đã được kiểm chứng bằng điều kiện và assertion phù hợp chưa, cùng các giới hạn, test chưa chạy và defect còn mở.

**Câu 4.** Vì sao vẫn cần theo dõi chỉ số dịch vụ sau khi đã kiểm thử trước phát hành?  
**Đáp án:** Tải, dữ liệu thật, cấu hình triển khai và phụ thuộc bên ngoài có thể tạo ra điều kiện chưa quan sát trong môi trường thử. Giám sát giúp phát hiện, đánh giá và giảm ảnh hưởng khi sự cố xảy ra.

## Ghi nhớ

Mọi hoạt động kiểm thử nên bắt đầu từ câu hỏi **"quyết định hoặc rủi ro nào cần bằng chứng?"**. Sau đó mới chọn cấp độ, loại kiểm thử, dữ liệu, môi trường, kỹ thuật thủ công hay tự động và cách báo cáo kết quả.

Kiểm thử tốt vừa **phát hiện và phòng ngừa khiếm khuyết**, vừa **xác minh việc thực hiện yêu cầu**, **xác nhận giá trị đối với người dùng**, **giảm rủi ro nghiệp vụ/kỹ thuật** và **hỗ trợ quyết định trong phát triển lẫn vận hành**. Bằng chứng luôn có phạm vi và giới hạn; trình bày rõ những giới hạn ấy là một phần thiết yếu của chuyên môn kiểm thử.
