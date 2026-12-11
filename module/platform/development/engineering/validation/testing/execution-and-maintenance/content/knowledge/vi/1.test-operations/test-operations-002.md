# Quan hệ giữa thiết kế test, triển khai test, thực thi và đánh giá kết quả

Trong một đợt kiểm thử, thiết kế test, triển khai test, thực thi và đánh giá kết quả là bốn hoạt động liên kết chặt chẽ. Chúng biến yêu cầu và rủi ro của sản phẩm thành bằng chứng có thể kiểm tra, rồi dùng bằng chứng đó để quyết định chất lượng và mức độ sẵn sàng phát hành.

Có thể hiểu ngắn gọn: **thiết kế xác định cần kiểm tra điều gì và kết quả mong đợi là gì; triển khai chuẩn bị cách kiểm tra; thực thi tạo ra kết quả thực tế; đánh giá giải thích kết quả và quyết định bước tiếp theo.** Quy trình thường lặp lại. Một lỗi được phát hiện có thể khiến nhóm bổ sung trường hợp kiểm thử, sửa dữ liệu hoặc môi trường, cập nhật script, rồi chạy lại.

## 1. Bốn hoạt động trong cùng một vòng kiểm thử

| Hoạt động | Câu hỏi chính | Đầu ra thường gặp |
| --- | --- | --- |
| Thiết kế test (test design) | Cần kiểm tra điều gì, vì sao và kết quả đúng phải như thế nào? | Điều kiện kiểm thử, trường hợp kiểm thử, dữ liệu dự kiến, mức ưu tiên và tiêu chí bao phủ |
| Triển khai test (test implementation) | Làm thế nào để thực hiện các trường hợp đã thiết kế một cách nhất quán? | Test script hoặc hướng dẫn kiểm thử thủ công, fixture, dữ liệu, cấu hình, môi trường và assertion |
| Thực thi test (test execution) | Khi chạy trên một phiên bản cụ thể, hệ thống thực sự hoạt động ra sao? | Trạng thái từng test, log, ảnh chụp, request/response, báo cáo và thông tin lần chạy |
| Đánh giá kết quả (test evaluation) | Bằng chứng cho thấy điều gì, còn rủi ro nào và có đạt điều kiện kết thúc không? | Phân loại lỗi, báo cáo kiểm thử, đánh giá độ bao phủ, quyết định đạt/chưa đạt và hành động tiếp theo |

Mối quan hệ có thể hình dung như sau:

```mermaid
flowchart LR
    A[Thiết kế test] --> B[Triển khai test]
    B --> C[Thực thi test]
    C --> D[Đánh giá kết quả]
    D -->|Thiếu bao phủ hoặc yêu cầu thay đổi| A
    D -->|Cần sửa script, dữ liệu hoặc môi trường| B
    D -->|Cần xác nhận sau khi sửa| C
    D --> E[Quyết định theo tiêu chí phát hành]
```

Các hoạt động có thể diễn ra lặp lại trong từng sprint hoặc pipeline CI/CD. Một test case được thiết kế tốt nhưng triển khai sai vẫn có thể cho kết quả sai. Một script chạy thành công cũng chưa chứng minh sản phẩm đúng nếu assertion không kiểm tra đúng yêu cầu. Vì vậy, cần duy trì liên kết và khả năng truy vết giữa yêu cầu, test case, script, lần chạy và defect.

## 2. Thiết kế test xác định phạm vi và kết quả mong đợi

Thiết kế test bắt đầu từ yêu cầu, tiêu chí chấp nhận, đặc tả giao diện/API, mô hình dữ liệu, kiến trúc và các rủi ro đã biết. Người thiết kế phân tích những hành vi cần kiểm tra, điều kiện đầu vào, trạng thái hệ thống, các nhánh xử lý và hậu quả nếu chức năng hoạt động sai.

Một thiết kế có thể sử dụng nhiều kỹ thuật tùy đặc điểm chức năng:

- **Phân vùng tương đương:** chia dữ liệu thành các nhóm dự kiến được xử lý giống nhau, chẳng hạn mã giảm giá hợp lệ, hết hạn và không tồn tại.
- **Phân tích giá trị biên:** tập trung vào giới hạn như số lượng bằng 0, bằng ngưỡng tối đa, thấp hơn hoặc cao hơn ngưỡng.
- **Bảng quyết định:** kiểm tra tổ hợp điều kiện và hành động, hữu ích khi kết quả phụ thuộc nhiều quy tắc nghiệp vụ.
- **Kiểm thử chuyển trạng thái:** xác minh các chuyển đổi hợp lệ và không hợp lệ, chẳng hạn đơn hàng từ `PENDING` sang `PAID` hoặc `CANCELLED`.
- **Thiết kế dựa trên rủi ro:** ưu tiên luồng có tác động lớn, xác suất lỗi cao hoặc khó phát hiện sau khi phát hành.

Mỗi test case nên đủ rõ để người khác có thể thực hiện và đánh giá độc lập. Tùy quy trình của nhóm, test case thường có các trường:

| Trường | Ý nghĩa |
| --- | --- |
| ID và liên kết yêu cầu | Nhận diện test case và truy ngược về yêu cầu hoặc rủi ro |
| Mục tiêu/điều kiện kiểm thử | Nêu hành vi hoặc thuộc tính cần xác minh |
| Tiền điều kiện | Trạng thái hệ thống, quyền truy cập và dữ liệu cần có trước khi chạy |
| Bước thực hiện | Các thao tác hoặc lời gọi cần thực hiện |
| Dữ liệu đầu vào | Giá trị cụ thể và biến thể cần kiểm tra |
| Kết quả mong đợi | Điều kiện quan sát được để xác định đúng hoặc sai |
| Mức ưu tiên và loại test | Hỗ trợ chọn phạm vi chạy và phân tích bao phủ |

Kết quả mong đợi cần có thể quan sát hoặc xác minh. Ví dụ, thay vì ghi “thanh toán thành công”, hãy xác định đơn hàng chuyển sang trạng thái `PAID`, giao dịch được ghi nhận đúng một lần và tồn kho được cập nhật theo quy tắc. Nếu không xác định oracle (cơ sở để biết kết quả đúng), người thực thi có thể thao tác xong nhưng không thể kết luận đáng tin cậy.

Thiết kế cũng cần nêu phạm vi và tiêu chí bao phủ. Bao phủ có thể được đo theo yêu cầu, điều kiện nghiệp vụ, trạng thái, nhánh xử lý hoặc rủi ro. Chỉ đếm số lượng test case không cho biết các hành vi quan trọng đã được kiểm tra hay chưa.

## 3. Triển khai test biến thiết kế thành cách kiểm tra có thể lặp lại

Triển khai test chuyển test case thành quy trình thực hiện được. Với kiểm thử thủ công, đầu ra có thể là hướng dẫn thao tác, tài khoản, dữ liệu và cách thu thập bằng chứng. Với kiểm thử tự động, đầu ra thường gồm test code, fixture, helper, assertion, cấu hình chạy và tích hợp báo cáo.

Những phần cần chuẩn bị thường gồm:

1. **Môi trường:** phiên bản ứng dụng, dịch vụ phụ thuộc, cấu hình, quyền truy cập, endpoint và các feature flag cần thiết.
2. **Dữ liệu kiểm thử:** dữ liệu đầu vào, tài khoản, bản ghi liên quan và cách tạo, cô lập hoặc khôi phục dữ liệu sau mỗi lần chạy.
3. **Cơ chế thực hiện:** script, lệnh gọi API, thao tác giao diện hoặc hướng dẫn thủ công tương ứng với các bước đã thiết kế.
4. **Cơ chế xác minh:** assertion hoặc điểm kiểm tra để so sánh kết quả thực tế với kết quả mong đợi.
5. **Thu thập bằng chứng và dọn dẹp:** log, ảnh chụp, request/response, mã lần chạy và thao tác hoàn nguyên dữ liệu khi cần.

Triển khai phải giữ đúng ý nghĩa của test case. Nếu test case yêu cầu kiểm tra một giao dịch chỉ được ghi nhận một lần nhưng script chỉ xác minh HTTP status là `200`, script chưa kiểm tra đầy đủ hành vi cần thiết.

Ví dụ giả mã cho một test kiểm tra callback thanh toán:

```text
given:
  đơn hàng có trạng thái PENDING
  tồn kho sản phẩm là 5

when:
  gửi callback thanh toán SUCCESS với event_id duy nhất

then:
  trạng thái đơn hàng là PAID
  giao dịch được ghi nhận một lần
  tồn kho giảm đúng theo số lượng đã mua
```

Script có thể gọi API tạo đơn hàng, gửi callback, truy vấn trạng thái đơn và kiểm tra sổ giao dịch cùng tồn kho. Nếu các bước chuẩn bị và xác minh được đóng gói thành helper dùng chung, cần giữ helper dễ hiểu và bảo đảm không che khuất điều kiện thực sự đang được kiểm tra.

Một triển khai tốt có các đặc tính sau:

- **Tái lập:** cùng phiên bản, cấu hình và dữ liệu đầu vào tạo ra kết quả nhất quán.
- **Độc lập:** test không phụ thuộc thứ tự chạy hoặc dữ liệu còn sót lại từ test khác.
- **Có thể quan sát:** khi thất bại, log và bằng chứng đủ để xác định bước, dữ liệu và trạng thái liên quan.
- **Dễ bảo trì:** tên test phản ánh hành vi, dữ liệu được quản lý rõ ràng và phần dùng chung không tạo phụ thuộc khó hiểu.
- **Có truy vết:** ID test case hoặc yêu cầu được liên kết với test script và báo cáo chạy tương ứng.

## 4. Thực thi test tạo ra bằng chứng trên một phiên bản cụ thể

Thực thi là quá trình chạy test trên môi trường, dữ liệu và bản build đã xác định. Kết quả chỉ có ý nghĩa khi biết nó được tạo ra trong điều kiện nào. Vì vậy, mỗi đợt chạy nên ghi nhận tối thiểu mã phiên bản hoặc commit, cấu hình quan trọng, môi trường, bộ dữ liệu hoặc mã seed, thời điểm chạy và người hoặc pipeline khởi chạy.

Trước khi chạy, nhóm cần xác nhận môi trường sẵn sàng, dịch vụ phụ thuộc hoạt động, dữ liệu đã được chuẩn bị và các cấu hình khớp với mục tiêu kiểm thử. Một vòng smoke test ngắn có thể giúp phát hiện lỗi môi trường hoặc lỗi khởi động trước khi chạy bộ kiểm thử lớn.

Trong khi chạy, cần theo dõi tiến độ, log, tài nguyên và lỗi từ các dịch vụ phụ thuộc. Khi chạy song song, mỗi test hoặc worker cần dữ liệu và tài nguyên được cô lập phù hợp. Nếu nhiều test cùng sửa một bản ghi hoặc dùng chung tài khoản có trạng thái thay đổi, kết quả có thể không ổn định.

Sau khi chạy, lưu kết quả và bằng chứng theo cùng một mã lần chạy. Các trạng thái phổ biến gồm:

| Trạng thái | Cách hiểu |
| --- | --- |
| `PASS` | Các bước và điều kiện xác minh đều đạt kết quả mong đợi |
| `FAIL` | Có bằng chứng cho thấy hành vi thực tế không đáp ứng kết quả mong đợi |
| `BLOCKED` | Không thể đánh giá do môi trường, dữ liệu, quyền truy cập hoặc phụ thuộc bị lỗi |
| `NOT RUN` | Test chưa được thực thi trong phạm vi lần chạy đó |
| `FLAKY` | Test cho kết quả không nhất quán trong điều kiện được cho là tương đương; cần điều tra nguyên nhân |

Không nên tự động xem `BLOCKED`, `NOT RUN` hoặc `FLAKY` là `PASS`. Nếu cần chạy lại, hãy lưu cả kết quả ban đầu, lý do chạy lại và kết quả sau đó để không làm mất dấu hiệu của sự cố.

## 5. Đánh giá kết quả chuyển dữ liệu chạy thành quyết định

Đánh giá kết quả gồm hai cấp độ. Ở cấp độ từng test, người đánh giá so sánh kết quả thực tế với oracle đã xác định trong thiết kế. Ở cấp độ toàn đợt, nhóm xem xét độ bao phủ, mức độ nghiêm trọng của lỗi, chất lượng bằng chứng, các test chưa chạy và tiêu chí kết thúc.

Khi một test thất bại, cần phân loại nguyên nhân trước khi kết luận sản phẩm có defect. Các nhóm nguyên nhân thường gặp:

- **Defect sản phẩm:** ứng dụng thực hiện sai yêu cầu hoặc vi phạm một thuộc tính đã xác định.
- **Defect test:** test case, script hoặc assertion sai; dữ liệu không phù hợp với mục tiêu kiểm tra.
- **Sự cố môi trường/phụ thuộc:** dịch vụ không sẵn sàng, cấu hình sai, mạng gián đoạn hoặc tài nguyên cạn kiệt.
- **Kết quả không ổn định:** thời điểm chạy, dữ liệu dùng chung, thứ tự thực thi hoặc phụ thuộc không được kiểm soát làm kết quả thay đổi.

Việc phân loại cần dựa trên bằng chứng như log ứng dụng, log test runner, request/response, trạng thái cơ sở dữ liệu, cấu hình và lịch sử lần chạy. Một mã thoát khác 0 hoặc một dòng báo lỗi không đủ để xác định nguyên nhân.

Khi xác nhận defect, báo cáo nên nêu phiên bản bị ảnh hưởng, môi trường, điều kiện tiên quyết, các bước tái hiện, kết quả mong đợi, kết quả thực tế, mức độ ảnh hưởng và bằng chứng đính kèm. Sau khi sửa, chạy lại test liên quan để xác nhận lỗi đã được xử lý; tiếp đó chạy kiểm thử hồi quy ở phạm vi phù hợp để phát hiện tác động phụ.

Đánh giá toàn đợt cần đối chiếu với tiêu chí vào/ra đã thống nhất. Ví dụ, tiêu chí kết thúc có thể yêu cầu tất cả test ưu tiên cao đã chạy, không còn defect nghiêm trọng chưa xử lý, các yêu cầu trọng yếu đạt mức bao phủ đã đặt ra và mọi trường hợp bị chặn đều có quyết định xử lý. Tỷ lệ pass cao không tự động đồng nghĩa có thể phát hành nếu các luồng quan trọng chưa được kiểm tra.

Một số chỉ số hỗ trợ đánh giá:

| Chỉ số | Giá trị sử dụng | Cần lưu ý |
| --- | --- | --- |
| Bao phủ yêu cầu hoặc rủi ro | Cho biết phần phạm vi đã có kiểm thử | Phải kiểm tra chất lượng test case, không chỉ sự tồn tại của liên kết |
| Tỷ lệ `PASS`/`FAIL`/`BLOCKED` | Cho thấy tình trạng của lần chạy | Luôn nêu mẫu số và phạm vi test đã chọn |
| Defect theo mức độ nghiêm trọng | Hỗ trợ đánh giá tác động còn lại | Cần xét cả defect chưa phát hiện và rủi ro chưa được kiểm tra |
| Tỷ lệ test flaky | Cho biết độ tin cậy của bộ test | Cần theo dõi xu hướng và nguyên nhân, không chỉ một lần chạy |
| Thời gian thực thi | Hỗ trợ lập lịch và tối ưu pipeline | Rút ngắn thời gian không được làm mất kiểm tra quan trọng |

## 6. Ví dụ xuyên suốt: kiểm tra thanh toán đơn hàng

Giả sử yêu cầu là: khi cổng thanh toán xác nhận thành công, đơn hàng chuyển sang `PAID`; một giao dịch chỉ được xử lý một lần. Khi thanh toán thất bại hoặc callback được gửi lặp, hệ thống không được ghi nhận thanh toán hoặc trừ tồn kho nhiều lần.

**Ở bước thiết kế**, nhóm xác định các điều kiện cần kiểm tra: callback thành công, callback thất bại, callback trùng `event_id`, callback đến chậm và callback không hợp lệ. Mỗi điều kiện có tiền điều kiện, dữ liệu và kết quả mong đợi. Nhóm ưu tiên callback trùng vì xử lý lặp có thể gây sai lệch giao dịch và tồn kho.

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Callback thành công lần đầu | Đơn hàng thành `PAID`, giao dịch được ghi nhận một lần, tồn kho cập nhật đúng |
| Callback thất bại | Đơn hàng không thành `PAID`, không ghi nhận khoản thanh toán thành công |
| Gửi lại callback thành công với cùng `event_id` | Không tạo giao dịch hoặc trừ tồn kho lần thứ hai |
| Callback có chữ ký không hợp lệ | Bị từ chối và không làm thay đổi trạng thái đơn hàng |

**Ở bước triển khai**, nhóm tạo dữ liệu đơn hàng có tồn kho xác định, cấu hình cổng thanh toán sandbox, viết helper gửi callback và truy vấn trạng thái đơn hàng. Assertion kiểm tra cả trạng thái đơn, số giao dịch và số lượng tồn kho. Dữ liệu được khôi phục sau mỗi test để các lần chạy độc lập.

**Ở bước thực thi**, pipeline chạy các test trên một build cụ thể và lưu commit, môi trường, log callback, phản hồi API cùng báo cáo test. Nếu callback thành công lần đầu đạt nhưng callback lặp làm phát sinh hai giao dịch, test tương ứng được ghi nhận `FAIL` kèm bằng chứng.

**Ở bước đánh giá**, nhóm tái hiện lỗi, xác định đây là defect xử lý tính idempotent của sản phẩm, tạo báo cáo defect và đánh giá ảnh hưởng đến các luồng thanh toán khác. Sau khi sửa, nhóm chạy lại test callback lặp và bộ hồi quy thanh toán liên quan. Chỉ khi bằng chứng đạt tiêu chí đã thống nhất, nhóm mới kết luận phạm vi này đã được xác minh.

Ví dụ cho thấy mỗi bước phụ thuộc vào chất lượng của bước trước và tạo đầu vào cho bước sau. Nếu thiết kế không có trường hợp callback lặp, triển khai không thể tự chứng minh hệ thống xử lý lặp đúng. Nếu assertion không kiểm tra số giao dịch, thực thi có thể báo `PASS` dù dữ liệu nghiệp vụ sai. Nếu đánh giá bỏ qua một test `BLOCKED`, báo cáo tổng thể có thể tạo cảm giác an toàn không đúng thực tế.

## 7. Duy trì vòng kiểm thử trong CI/CD

Sau khi test được đưa vào pipeline, thiết kế và triển khai cần được cập nhật cùng sản phẩm. Khi yêu cầu hoặc API thay đổi, nhóm kiểm tra các test case liên quan, kết quả mong đợi, dữ liệu, fixture và script. Test không còn phù hợp cần được sửa hoặc loại bỏ có kiểm soát; test mới phải được gắn với yêu cầu hoặc rủi ro tương ứng.

Flaky test làm giảm niềm tin vào kết quả pipeline. Khi phát hiện, hãy giữ lại log và lịch sử lần chạy để điều tra các nguyên nhân như phụ thuộc thời gian, chờ cố định, dữ liệu dùng chung, thứ tự chạy, tài nguyên cạnh tranh hoặc dịch vụ ngoài không ổn định. Có thể dùng retry có giới hạn để hỗ trợ chẩn đoán hoặc giảm gián đoạn tạm thời, nhưng phải ghi nhận lần thất bại đầu tiên và theo dõi test cần sửa. Retry không được biến một lỗi không ổn định thành kết quả đạt mà không có giải thích.

Để bộ test dễ vận hành lâu dài:

- Chạy smoke test sớm để kiểm tra khả năng khởi động và các luồng thiết yếu.
- Chọn bộ hồi quy theo rủi ro và phạm vi thay đổi; chạy bộ rộng hơn ở các mốc phù hợp.
- Dùng dữ liệu riêng cho từng test, cơ chế reset rõ ràng và cấu hình có thể kiểm soát.
- Lưu báo cáo, log và bằng chứng theo build hoặc mã lần chạy để so sánh giữa các lần.
- Theo dõi test chậm, flaky hoặc trùng lặp; giao người phụ trách và xử lý nguyên nhân gốc.
- Rà soát liên kết giữa yêu cầu, test case, script và defect khi chức năng thay đổi.

## 8. Những sai lệch thường gặp và cách phòng tránh

| Sai lệch | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Thiết kế chỉ ghi bước thao tác, thiếu kết quả mong đợi | Không có cơ sở kết luận đúng/sai | Xác định oracle và điều kiện quan sát cho từng test case |
| Script không thực hiện đủ ý định của test case | Tạo cảm giác bao phủ nhưng bỏ sót lỗi | Rà soát liên kết giữa test case, bước script và assertion |
| Dữ liệu hoặc môi trường không được kiểm soát | Kết quả khó tái lập, dễ phát sinh flaky test | Ghi nhận cấu hình, cô lập dữ liệu và chuẩn hóa bước chuẩn bị |
| Chạy lại nhưng ghi đè kết quả lần đầu | Mất dấu hiệu lỗi và khó điều tra | Lưu từng lần chạy, lý do retry và bằng chứng riêng |
| Chỉ báo cáo tỷ lệ pass | Che khuất test bị chặn, chưa chạy hoặc rủi ro chưa bao phủ | Báo cáo đầy đủ trạng thái, phạm vi, defect và tiêu chí kết thúc |
| Sửa sản phẩm nhưng không chạy hồi quy | Có thể đưa lỗi cũ hoặc lỗi phụ trở lại | Retest defect và chọn bộ hồi quy theo vùng ảnh hưởng |

Một vòng kiểm thử đáng tin cậy cần giữ được chuỗi truy vết: **yêu cầu/rủi ro → thiết kế test → test case → triển khai/script → lần thực thi → bằng chứng và defect → đánh giá, quyết định**. Khi chuỗi này đầy đủ, nhóm có thể giải thích đã kiểm tra điều gì, kết quả được tạo ra trong điều kiện nào, lỗi được xử lý ra sao và phần rủi ro nào còn tồn tại. Đây là nền tảng để tổ chức các đợt kiểm thử có thể tái lập, phân tích được và vận hành ổn định trong CI/CD.
