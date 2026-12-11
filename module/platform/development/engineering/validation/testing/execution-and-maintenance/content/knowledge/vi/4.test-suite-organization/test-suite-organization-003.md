# Phân nhóm smoke, regression và bộ kiểm tra chuyên biệt

Một dự án có thể có hàng trăm hoặc hàng nghìn trường hợp kiểm thử. Nếu mọi lần thay đổi đều chạy toàn bộ test suite, phản hồi có thể quá chậm; nếu chỉ chạy một nhóm nhỏ, nhóm có thể bỏ sót lỗi ảnh hưởng đến chức năng cũ hoặc những yêu cầu chất lượng đặc thù. Vì vậy, bộ kiểm thử cần được tổ chức thành các nhóm có mục đích rõ ràng, có điều kiện thực thi phù hợp và có thể lựa chọn theo rủi ro của từng thay đổi.

Ba nhóm thường gặp là **smoke**, **regression** và **các bộ kiểm tra chuyên biệt**. Smoke suite xác minh nhanh rằng bản build hoặc môi trường đủ ổn định để tiếp tục kiểm tra. Regression suite tìm lỗi phát sinh do thay đổi mới ảnh hưởng đến hành vi đã có. Bộ kiểm tra chuyên biệt tập trung vào một loại rủi ro hoặc thuộc tính chất lượng như hiệu năng, bảo mật, khả năng truy cập, tương thích hay phục hồi.

Các nhóm này bổ trợ cho nhau. Một test có thể đồng thời mang nhãn smoke và regression nếu nó vừa kiểm tra luồng trọng yếu vừa bảo vệ hành vi cũ. Do đó, cách tổ chức hiệu quả thường dựa trên mục đích, thuộc tính và metadata của test, thay vì tạo các bản sao test case cho từng nhóm. Việc phân nhóm tốt giúp CI/CD cung cấp phản hồi nhanh ở giai đoạn đầu, kiểm tra hồi quy có trọng tâm và dành tài nguyên phù hợp cho những kiểm tra sâu hơn.

## Kết quả học tập

Sau bài học, người học có thể:

- Giải thích mục đích và đặc điểm của smoke suite, regression suite và bộ kiểm tra chuyên biệt.
- Chọn nhóm kiểm thử phù hợp theo loại thay đổi, mức rủi ro và giai đoạn pipeline.
- Thiết kế tiêu chí đưa test vào một suite và xác định điều kiện chạy của suite.
- Tổ chức test bằng tag, metadata, cấu trúc thư mục hoặc cấu hình có thể bảo trì.
- Tránh các vấn đề như smoke suite phình to, regression suite chạy quá lâu và bộ kiểm tra chuyên biệt thiếu dữ liệu hoặc môi trường.
- Theo dõi độ tin cậy, thời gian chạy và mức độ bao phủ của từng suite trong CI/CD.

## Vì sao cần phân nhóm bộ kiểm thử?

Một test suite là tập hợp các trường hợp kiểm thử được quản lý và thực thi theo một mục tiêu hoặc quy tắc lựa chọn. Nhóm có thể tổ chức suite theo chức năng, mức kiểm thử, thuộc tính chất lượng, mức rủi ro, loại dữ liệu hoặc thời điểm chạy. Một test case có thể thuộc nhiều nhóm tùy mục đích sử dụng.

Nếu không có cách phân nhóm, nhóm thường gặp ba vấn đề:

- **Phản hồi chậm:** mọi test chạy cùng lúc, khiến lập trình viên phải chờ lâu mới biết thay đổi có làm hỏng luồng cơ bản hay không.
- **Phạm vi không rõ:** người vận hành không biết một lần chạy đã kiểm tra luồng nào, bỏ qua phần nào và kết quả có đủ cho quyết định tiếp theo không.
- **Chi phí bảo trì tăng:** test trùng lặp, phụ thuộc lẫn nhau hoặc được lựa chọn bằng các quy tắc khó hiểu; khi một test lỗi, nhóm khó xác định suite nào cần chạy lại.

Phân nhóm tạo ra các lớp phản hồi. Nhóm có thể chạy kiểm tra nhanh ngay sau khi build, chạy hồi quy theo phạm vi ảnh hưởng trên pull request hoặc trước phát hành, rồi chạy các kiểm tra chuyên biệt theo lịch hay trong môi trường phù hợp. Cách tổ chức này cân bằng tốc độ phản hồi, độ bao phủ và chi phí thực thi.

Phân nhóm không tự làm tăng chất lượng. Một suite chỉ hữu ích nếu test có kỳ vọng đúng, dữ liệu có thể tái lập, kết quả đáng tin cậy và phạm vi được mô tả chính xác. Tên suite không thay thế bằng chứng về những gì thực sự đã chạy.

## Smoke suite: kiểm tra nhanh khả năng hoạt động cơ bản

Smoke test là các kiểm tra ngắn, tập trung vào những hành vi cốt lõi để xác định bản build hoặc môi trường có đủ điều kiện cho các hoạt động kiểm thử tiếp theo hay không. Smoke suite thường được chạy sau khi build, triển khai lên môi trường kiểm thử hoặc khởi tạo một phiên bản mới.

Mục tiêu của smoke suite là trả lời câu hỏi: “Bản này có hoạt động ở mức cơ bản để tiếp tục kiểm tra không?” Nó không nhằm chứng minh mọi chức năng đều đúng hoặc thay thế regression suite.

### Đặc điểm của smoke suite

Một smoke suite tốt thường có các đặc điểm:

- **Phạm vi nhỏ:** chỉ chọn luồng trọng yếu và kiểm tra khả năng sử dụng cơ bản.
- **Thời gian ngắn:** có thể chạy thường xuyên để cung cấp phản hồi sớm.
- **Kết quả rõ ràng:** điều kiện đạt hoặc thất bại có thể xác định tự động, hạn chế phán đoán mơ hồ.
- **Phụ thuộc tối thiểu:** tránh cần dữ liệu phức tạp hoặc dịch vụ không thiết yếu nếu có thể.
- **Độ ổn định cao:** thất bại cần phản ánh vấn đề thật của bản build hoặc môi trường.
- **Có tính đại diện:** bao phủ những điểm mà nếu hỏng sẽ khiến các kiểm thử tiếp theo không còn ý nghĩa.

Ví dụ với một hệ thống thương mại điện tử, smoke suite có thể xác minh ứng dụng khởi động được, trang chính tải thành công, người dùng thử nghiệm đăng nhập được, danh sách sản phẩm hiển thị và một đơn hàng thử có thể được tạo đến bước xác nhận. Nếu dịch vụ định danh không hoạt động, các kiểm tra cần đăng nhập có thể bị chặn; báo cáo phải chỉ ra phụ thuộc này thay vì đánh dấu chúng là đạt.

### Chọn test cho smoke suite

Nên chọn test dựa trên tác động nếu luồng bị hỏng, tần suất sử dụng, mức độ phụ thuộc và khả năng phát hiện lỗi sớm. Các câu hỏi hữu ích:

- Nếu chức năng này hỏng, phần lớn hoạt động phía sau có bị chặn không?
- Đây có phải luồng chính mà người dùng hoặc hệ thống khác thường xuyên sử dụng không?
- Test có thể chạy nhanh và ổn định sau mỗi build không?
- Kết quả có chỉ ra rõ vấn đề ở ứng dụng, dịch vụ phụ thuộc hay môi trường không?
- Test có kiểm tra một điều kiện thiết yếu thay vì lặp lại nhiều chi tiết nhỏ không?

Không nên đưa mọi test dễ chạy vào smoke suite. Một test nhanh nhưng ít giá trị phát hiện lỗi sẽ làm tăng thời gian và tạo cảm giác bao phủ lớn hơn thực tế. Ngược lại, một test có giá trị cao nhưng phụ thuộc vào dữ liệu phức tạp hoặc dịch vụ bên ngoài không ổn định có thể cần được thiết kế lại trước khi đưa vào smoke suite.

### Xử lý khi smoke thất bại

Smoke suite thường được dùng như một cổng kiểm tra ban đầu. Nếu một kiểm tra trọng yếu thất bại, pipeline có thể dừng các bước tốn tài nguyên hơn và báo trạng thái để nhóm điều tra. Trước khi kết luận build không dùng được, cần xác định thất bại đến từ mã, cấu hình, dữ liệu, môi trường hay chính test.

Một số nguyên tắc:

- Lưu log, revision, build và thông tin môi trường của lần chạy.
- Xác định test thất bại có thực sự thuộc phạm vi smoke và có còn hợp lệ không.
- Phân biệt **Failed** với **Blocked** khi dịch vụ hoặc điều kiện tiên quyết không sẵn sàng.
- Không tự động bỏ qua test trọng yếu chỉ để pipeline chuyển sang màu xanh.
- Chỉ chạy tiếp các suite phụ thuộc khi điều kiện cần thiết đã được khôi phục hoặc có quyết định ngoại lệ rõ ràng.

Smoke suite nên nhỏ và đáng tin. Nếu nó trở thành một bộ kiểm thử toàn diện kéo dài hàng giờ, nhóm đã mất mục tiêu phản hồi nhanh ban đầu.

## Regression suite: bảo vệ hành vi đã có

Kiểm thử hồi quy (regression testing) xác minh rằng thay đổi mới không làm hỏng hành vi đã hoạt động trước đó. Regression suite tập hợp các test được chọn để kiểm tra những hành vi có nguy cơ bị ảnh hưởng bởi thay đổi hoặc có mức độ quan trọng cao đối với sản phẩm.

Không phải mọi test trong regression suite đều phải chạy ở mọi lần commit. Nhóm có thể có một tập hồi quy nhanh cho pull request, tập rộng hơn cho build tích hợp và toàn bộ hồi quy trước phát hành hoặc theo lịch. Phạm vi lựa chọn phụ thuộc vào tác động thay đổi, lịch sử lỗi, kiến trúc và thời gian phản hồi cần thiết.

### Nguồn test cho regression suite

Regression suite thường được hình thành từ nhiều nguồn:

- Test cho chức năng trọng yếu và luồng nghiệp vụ chính.
- Test đã phát hiện defect trong các phiên bản trước.
- Test cho thành phần dùng chung hoặc có nhiều phụ thuộc.
- Test bảo vệ hợp đồng API, định dạng dữ liệu hoặc tích hợp.
- Test cho các trường hợp biên từng gây lỗi.
- Test liên quan trực tiếp đến mã, cấu hình hoặc schema vừa thay đổi.

Khi một defect được sửa, nhóm nên cân nhắc bổ sung một test có khả năng tái hiện lỗi vào suite phù hợp. Test đó giúp phát hiện việc lỗi quay trở lại ở những thay đổi sau. Trước khi thêm, cần xem xét liệu đã có test khác bao phủ cùng hành vi hay chưa để tránh trùng lặp không cần thiết.

### Chọn phạm vi hồi quy

Có thể chọn phạm vi theo ba mức:

| Phạm vi | Cách lựa chọn | Thời điểm thường dùng |
|---|---|---|
| Hồi quy có mục tiêu | Test liên quan trực tiếp đến file, thành phần, API hoặc luồng bị thay đổi | Trong quá trình phát triển, pull request hoặc sau bản sửa |
| Hồi quy mở rộng | Test của các thành phần phụ thuộc, luồng nghiệp vụ liên quan và khu vực có lịch sử lỗi | Build tích hợp, trước khi hợp nhất thay đổi lớn |
| Hồi quy đầy đủ | Tập test hồi quy rộng nhất đã được xác định cho sản phẩm | Trước phát hành lớn, theo lịch hoặc sau thay đổi có phạm vi rộng |

Phân tích tác động thay đổi giúp chọn test nhưng không phải lúc nào cũng đầy đủ. Một thay đổi nhỏ ở thư viện dùng chung có thể ảnh hưởng đến nhiều luồng. Nếu không thể xác định chắc chắn phạm vi ảnh hưởng, nên mở rộng kiểm tra hoặc bổ sung kiểm thử thăm dò ở khu vực liên quan.

### Regression suite không đồng nghĩa với chạy lại mọi thứ

Một regression suite hiệu quả được chọn theo rủi ro và được rà soát thường xuyên. Nếu mọi test từng được viết đều được giữ trong một suite duy nhất, suite có thể tăng thời gian chạy mà không tăng tương ứng khả năng phát hiện lỗi. Test lỗi thời, trùng lặp hoặc có độ tin cậy thấp cần được cập nhật, thay thế hoặc loại bỏ theo quy trình có kiểm soát.

Nhóm cũng nên cân bằng test ở nhiều mức. Test đơn vị và thành phần thường nhanh, giúp khoanh vùng lỗi; test tích hợp xác minh ranh giới giữa các thành phần; test end-to-end xác nhận luồng người dùng nhưng thường tốn thời gian và nhạy với môi trường. Không nên chỉ dựa vào test giao diện để thay thế mọi kiểm tra ở mức thấp.

## Bộ kiểm tra chuyên biệt: tập trung vào một thuộc tính hoặc rủi ro

Bộ kiểm tra chuyên biệt (specialized test suite) tập hợp các test nhằm đánh giá một khía cạnh chất lượng, điều kiện vận hành hoặc nhóm rủi ro cụ thể. Những kiểm tra này có thể đòi hỏi công cụ, dữ liệu, môi trường hoặc người đánh giá có chuyên môn riêng.

Các suite chuyên biệt phổ biến gồm:

| Loại suite | Mục tiêu | Ví dụ nội dung |
|---|---|---|
| Hiệu năng và tải | Đánh giá thời gian phản hồi, thông lượng, khả năng mở rộng và hành vi khi tải tăng | Load test, stress test, soak test, kiểm tra spike |
| Bảo mật | Tìm điểm yếu trong xác thực, phân quyền, xử lý dữ liệu và bề mặt tấn công | Kiểm tra quyền truy cập, dependency, cấu hình và kiểm thử bảo mật chuyên sâu |
| Tương thích | Xác minh hành vi trên nền tảng, trình duyệt, thiết bị hoặc phiên bản được hỗ trợ | Ma trận trình duyệt, hệ điều hành, thiết bị và độ phân giải |
| Khả năng truy cập | Kiểm tra khả năng sử dụng với các nhu cầu và công nghệ hỗ trợ khác nhau | Điều hướng bàn phím, nhãn điều khiển, tương phản và screen reader |
| Độ bền và phục hồi | Đánh giá hành vi khi có lỗi dịch vụ, mất kết nối hoặc khôi phục | Ngắt kết nối, khởi động lại dịch vụ, retry và phục hồi dữ liệu |
| Tích hợp và hợp đồng | Bảo đảm các thành phần trao đổi dữ liệu theo giao ước | API contract, schema, tương thích ngược và xử lý lỗi |
| Di trú dữ liệu | Xác minh chuyển đổi schema và dữ liệu giữa các phiên bản | Kiểm tra tính toàn vẹn, số lượng bản ghi, rollback và tương thích |
| Định vị và ngôn ngữ | Kiểm tra nội dung, định dạng và hành vi theo locale | Ngày giờ, tiền tệ, ký tự, độ dài chuỗi và quy tắc địa phương |

Danh sách này không bắt buộc áp dụng toàn bộ cho mọi sản phẩm. Nhóm cần chọn suite dựa trên yêu cầu, ngành nghề, mức độ ảnh hưởng và kiến trúc thực tế. Một hệ thống xử lý dữ liệu nhạy cảm có thể cần kiểm tra bảo mật và phân quyền thường xuyên hơn; một sản phẩm có nhiều thiết bị hỗ trợ có thể cần ma trận tương thích rộng hơn.

### Đặc điểm vận hành

Suite chuyên biệt có thể cần:

- Môi trường chuyên dụng hoặc dữ liệu được kiểm soát.
- Thiết bị, trình duyệt, dịch vụ hoặc tài khoản có cấu hình xác định.
- Công cụ đo lường và ngưỡng đánh giá được thống nhất.
- Khoảng thời gian thực thi dài hơn và lịch chạy riêng.
- Người có chuyên môn phân tích kết quả và xác nhận ngoại lệ.
- Quy trình làm sạch dữ liệu và khôi phục môi trường sau khi chạy.

Ví dụ, kiểm thử tải cần có mục tiêu về số người dùng đồng thời, tốc độ tăng tải, thời lượng, dữ liệu và ngưỡng chấp nhận. Một con số thời gian phản hồi riêng lẻ không đủ kết luận hệ thống đáp ứng yêu cầu nếu chưa biết tải, phân vị đo lường, tài nguyên và điều kiện môi trường.

Tương tự, một công cụ quét bảo mật không thể chứng minh hệ thống an toàn tuyệt đối. Kết quả cần được chuyên gia xem xét, xác minh khả năng khai thác và đánh giá tác động trong bối cảnh ứng dụng.

## So sánh ba nhóm suite

| Tiêu chí | Smoke | Regression | Chuyên biệt |
|---|---|---|---|
| Câu hỏi chính | Bản build có đủ ổn định để tiếp tục không? | Thay đổi có làm hỏng hành vi đã có không? | Một thuộc tính hoặc rủi ro cụ thể có đáp ứng yêu cầu không? |
| Phạm vi | Nhỏ, tập trung vào luồng cốt lõi | Theo tác động thay đổi và rủi ro hồi quy | Theo chuyên môn hoặc thuộc tính chất lượng |
| Thời gian | Thường ngắn | Từ ngắn đến dài tùy mức hồi quy | Thường biến thiên; có thể dài hoặc cần môi trường riêng |
| Tần suất | Sau build hoặc triển khai quan trọng | Pull request, build tích hợp, trước phát hành hoặc theo lịch | Theo trigger, lịch, thay đổi rủi ro hoặc cổng phát hành |
| Môi trường | Môi trường kiểm tra nhanh, phụ thuộc tối thiểu | Môi trường tích hợp phù hợp với phạm vi | Có thể cần môi trường, dữ liệu và công cụ chuyên dụng |
| Kết quả | Cho phép hoặc chặn bước kiểm tra tiếp theo | Bằng chứng về độ ổn định của hành vi cũ | Đánh giá một thuộc tính, ngưỡng hoặc rủi ro cụ thể |
| Rủi ro nếu tổ chức kém | Quá rộng, chậm hoặc không ổn định | Quá lớn, trùng lặp hoặc thiếu liên quan | Thiếu chuyên môn, điều kiện chạy hoặc tiêu chí diễn giải |

Các nhóm không phải ba cấp độ chất lượng tăng dần. Smoke không phải phiên bản rút gọn có thể thay thế regression; regression cũng không bao phủ mọi thuộc tính của suite chuyên biệt. Một quyết định phát hành có thể cần bằng chứng từ cả ba nhóm tùy mức rủi ro.

## Tổ chức test bằng metadata và quy tắc lựa chọn

Khi test suite phát triển, việc duy trì các danh sách thủ công dễ dẫn đến trùng lặp và sai lệch. Có thể gắn metadata cho từng test để xác định mục đích, mức kiểm thử, phạm vi, rủi ro, thời gian chạy và điều kiện môi trường.

Ví dụ metadata minh họa:

~~~yaml
id: checkout-payment-idempotency
purpose:
  - regression
  - specialized
level: integration
area:
  - checkout
  - payment
risk: high
runtime: medium
requires:
  - payment-simulator
  - isolated-test-data
trigger:
  - pull-request-impact
  - pre-release
owner: payments-team
~~~

Đây là cấu trúc minh họa, không phải cú pháp bắt buộc của một framework cụ thể. Dự án nên chọn một bộ trường thống nhất và ánh xạ chúng sang cơ chế tag, annotation, marker hoặc cấu hình mà công cụ đang dùng.

Một test có thể mang nhiều tag. Ví dụ, test kiểm tra giao dịch thanh toán có thể vừa là regression vì bảo vệ hành vi đã có, vừa thuộc suite chuyên biệt về tính toàn vẹn giao dịch. Khi chạy smoke, hệ thống chọn các test được đánh dấu phù hợp với mục tiêu kiểm tra nhanh; khi chạy hồi quy thanh toán, hệ thống chọn nhóm regression theo khu vực và rủi ro.

### Quy tắc đặt tên và gắn tag

Tag nên mô tả thuộc tính ổn định và có ý nghĩa cho việc lựa chọn. Tránh tạo tag tùy tiện theo tên cá nhân, sprint hoặc trạng thái tạm thời nếu không có quy trình dọn dẹp. Một bộ tag cơ bản có thể gồm:

- **suite:smoke**, **suite:regression**, **suite:performance**, **suite:security**.
- **level:unit**, **level:integration**, **level:e2e**.
- **area:checkout**, **area:identity**, **area:catalog**.
- **risk:high**, **risk:medium**, **risk:low**.
- **runtime:short**, **runtime:medium**, **runtime:long**.
- **environment:staging**, **environment:dedicated-lab** nếu thật sự cần ràng buộc môi trường.

Tên và cách kết hợp tag phải được ghi trong tài liệu dự án. Không nên tạo quá nhiều tag gần nghĩa như smoke-fast, quick-smoke, critical-smoke nếu chưa có định nghĩa phân biệt. Khi đổi tag, cần kiểm tra các rule pipeline đang sử dụng để tránh vô tình bỏ test khỏi cổng bắt buộc.

### Cấu trúc thư mục hay metadata?

Có thể tổ chức theo thư mục, module, package hoặc metadata. Cấu trúc thư mục hữu ích khi test thuộc một thành phần rõ ràng và có vòng đời riêng. Metadata linh hoạt hơn khi một test thuộc nhiều suite hoặc nhiều nhóm rủi ro. Nhiều dự án kết hợp cả hai: thư mục thể hiện miền chức năng, tag thể hiện mục đích và điều kiện chạy.

Điều quan trọng là có một nguồn xác định test nào thuộc suite nào. Tránh duy trì một bản sao test trong thư mục smoke và một bản sao khác trong regression chỉ để chạy cùng một kịch bản. Bản sao có thể phát triển lệch nhau và làm mất liên kết giữa kết quả với test gốc.

## Đưa các suite vào CI/CD

CI/CD nên tổ chức các bước kiểm tra theo thời gian phản hồi và điều kiện phụ thuộc. Một mô hình tham khảo:

1. **Sau commit hoặc pull request:** kiểm tra tĩnh, unit test và smoke suite nhanh.
2. **Sau khi build hoặc triển khai lên môi trường tích hợp:** chạy regression có mục tiêu và các kiểm tra tích hợp cần thiết.
3. **Theo lịch hoặc trước phát hành:** chạy regression mở rộng, kiểm tra tương thích và các suite chuyên biệt theo rủi ro.
4. **Trước hoặc sau triển khai production theo chính sách:** chạy smoke sau triển khai, kiểm tra canary và giám sát các chỉ số vận hành phù hợp.

~~~mermaid
flowchart TD
    A["Commit / Pull request"] --> B["Build và kiểm tra tĩnh"]
    B --> C["Unit test"]
    C --> D["Smoke suite"]
    D --> E{"Build và luồng cốt lõi đạt?"}
    E -->|Không| F["Dừng bước phụ thuộc, báo lỗi và điều tra"]
    E -->|Có| G["Regression có mục tiêu"]
    G --> H["Tích hợp và triển khai môi trường kiểm thử"]
    H --> I["Regression mở rộng"]
    I --> J["Suite chuyên biệt theo rủi ro"]
    J --> K["Tổng hợp bằng chứng và đánh giá"]
    K --> L["Quyết định phát hành"]
    L --> M["Triển khai và smoke sau triển khai"]
~~~

Sơ đồ là một phương án tổ chức. Dự án có thể chạy song song các suite độc lập, bỏ qua một bước khi không liên quan hoặc kích hoạt kiểm tra chuyên biệt theo thay đổi. Mỗi lần bỏ qua cần có rule rõ ràng và lưu lại phạm vi thực tế đã chạy.

### Chọn trigger cho từng suite

| Trigger | Suite phù hợp | Lưu ý |
|---|---|---|
| Mỗi commit hoặc pull request | Unit, smoke nhanh, kiểm tra tĩnh | Giữ thời gian phản hồi ngắn và ổn định |
| Thay đổi trong một thành phần | Regression theo khu vực và phụ thuộc | Cần ánh xạ thay đổi với test liên quan |
| Thay đổi API hoặc schema | Contract, integration, migration và regression liên quan | Kiểm tra cả phía cung cấp và phía sử dụng hợp đồng |
| Thay đổi giao diện hoặc frontend | Smoke UI, regression giao diện, accessibility hoặc compatibility phù hợp | Dùng ma trận nền tảng dựa trên phạm vi hỗ trợ |
| Thay đổi xử lý dữ liệu hoặc truy vấn | Regression dữ liệu, hiệu năng và kiểm tra tính toàn vẹn | Chuẩn bị dữ liệu có quy mô đại diện |
| Trước phát hành | Regression mở rộng và suite chuyên biệt theo chính sách | Lưu kết quả gắn với đúng build phát hành |
| Theo lịch | Soak, hiệu năng, bảo mật hoặc kiểm tra dài hạn | Theo dõi chi phí và độ ổn định của môi trường |
| Sau triển khai | Smoke, canary và kiểm tra sức khỏe dịch vụ | Tránh tạo dữ liệu thật hoặc giao dịch không kiểm soát |

### Điều kiện cổng và cách xử lý thất bại

Mỗi suite cần có điều kiện quyết định rõ: test nào bắt buộc, ngưỡng nào được chấp nhận, khi nào pipeline dừng và ai có thể phê duyệt ngoại lệ. Với suite hiệu năng, ngưỡng có thể dựa trên phân vị thời gian phản hồi, thông lượng và tỷ lệ lỗi trong điều kiện tải đã định nghĩa. Với suite bảo mật, chính sách có thể quy định mức phát hiện nào chặn phát hành và cách xử lý phát hiện cần xác minh.

Không nên dùng một quy tắc “tất cả test đều phải đạt” mà không phân biệt trạng thái. Một test bị chặn do môi trường không giống một test phát hiện defect; một test bị cách ly vì flaky không thể được xem là đạt. Pipeline cần lưu riêng các trạng thái và liên kết bằng chứng để người có thẩm quyền quyết định.

Nếu dùng retry, cần giới hạn số lần, giữ kết quả lần chạy đầu và ghi nhận kết quả cuối. Retry giúp phát hiện tính không ổn định nhưng không được làm biến mất tín hiệu thất bại ban đầu.

## Ví dụ: tổ chức suite cho hệ thống đặt hàng

Giả sử một hệ thống đặt hàng có các chức năng đăng nhập, tìm sản phẩm, giỏ hàng, thanh toán, hoàn tiền và theo dõi đơn hàng. Nhóm có thể tổ chức như sau:

| Nhóm | Ví dụ test | Trigger |
|---|---|---|
| Smoke | Ứng dụng khởi động; đăng nhập; tìm sản phẩm; tạo đơn thử đến trạng thái xác nhận | Sau mỗi build hoặc triển khai môi trường kiểm thử |
| Regression nhanh | Tính tổng giỏ hàng; kiểm tra tồn kho; cập nhật trạng thái đơn; quyền xem đơn | Pull request ảnh hưởng đến catalog, cart, order hoặc identity |
| Regression mở rộng | Hủy đơn; hoàn tiền; gửi lại yêu cầu thanh toán; đồng bộ tồn kho; thông báo đơn hàng | Build tích hợp và trước phát hành |
| Hiệu năng | Tìm kiếm dưới tải; tạo đơn đồng thời; truy vấn lịch sử đơn | Theo lịch và trước thay đổi lớn về dữ liệu hoặc hạ tầng |
| Bảo mật | Phân quyền xem đơn; truy cập dữ liệu người dùng khác; xác thực API | Khi thay đổi identity, API, quyền hoặc theo lịch |
| Tương thích và truy cập | Quy trình đặt hàng trên trình duyệt/thiết bị hỗ trợ; điều hướng bàn phím và nhãn trường nhập | Khi thay đổi frontend và trước phát hành |
| Phục hồi | Mất kết nối dịch vụ thanh toán; retry; xử lý đơn ở trạng thái chờ | Khi thay đổi tích hợp và trong đợt kiểm tra độ bền |

Khi thay đổi cách tính tổng giỏ hàng, pipeline có thể chạy unit test cho công thức, smoke để xác nhận luồng đặt hàng cơ bản, regression liên quan đến giảm giá và thuế, rồi chạy thêm kiểm tra hiệu năng nếu truy vấn hoặc phép tính mới có nguy cơ làm tăng thời gian xử lý.

Khi thay đổi quyền xem đơn, smoke cơ bản có thể vẫn đạt vì người dùng hợp lệ truy cập được. Tuy nhiên, nhóm cần chạy suite bảo mật để xác minh người dùng không thể xem đơn của tài khoản khác, cùng regression cho luồng quản trị và hỗ trợ. Điều này cho thấy smoke không thể thay thế suite chuyên biệt dù nó đã xác nhận luồng chính hoạt động.

## Bảo trì và cải thiện chất lượng các suite

Suite cần được bảo trì cùng với mã sản phẩm. Khi yêu cầu, kiến trúc, API hoặc môi trường thay đổi, test có thể trở nên lỗi thời hoặc không còn đại diện. Một lịch rà soát định kỳ giúp phát hiện vấn đề trước khi chúng làm pipeline mất độ tin cậy.

### Theo dõi sức khỏe suite

Các chỉ số hữu ích gồm:

- Thời gian chạy trung bình và phân vị thời gian chạy của từng suite.
- Tỷ lệ passed, failed, blocked, skipped và not run.
- Tỷ lệ flaky test, số lần retry và số test bị cách ly.
- Tỷ lệ test không còn được thực thi hoặc không còn gắn với yêu cầu có hiệu lực.
- Số lượng test trùng lặp hoặc kiểm tra cùng một hành vi ở mức không cần thiết.
- Khả năng phát hiện defect và thời gian từ lúc thay đổi đến khi có phản hồi.
- Chi phí môi trường, runner, dữ liệu và công cụ chuyên biệt.

Không nên dùng tỷ lệ test đạt làm chỉ số chất lượng duy nhất. Một suite có 100% test đạt nhưng thiếu kiểm tra cho luồng quan trọng có thể kém giá trị hơn suite có một test thất bại rõ ràng đang phát hiện defect. Chỉ số cần được đọc cùng phạm vi, lịch sử và bằng chứng.

### Xử lý test chậm và flaky

Khi một suite chạy chậm, phân tích xem thời gian đến từ khởi tạo môi trường, chờ dịch vụ, truy vấn dữ liệu hay chính thao tác kiểm tra. Có thể chạy song song các test độc lập, dùng fixture hợp lý, giảm thao tác lặp hoặc chuyển kiểm tra phù hợp xuống mức thấp hơn. Không nên rút ngắn bằng cách bỏ qua hành vi quan trọng hoặc làm giảm độ tin cậy của assertion.

Flaky test có thể làm smoke thất bại ngẫu nhiên hoặc khiến regression tạo nhiều cảnh báo giả. Cần lưu lịch sử lần chạy, log, dữ liệu và trạng thái môi trường để xác định nguyên nhân. Nếu phải cách ly tạm thời, cần có chủ sở hữu, lý do, thời hạn và kế hoạch khôi phục. Test cách ly không được tính như đã đạt và phạm vi rủi ro do thiếu test cần được thể hiện trong báo cáo.

### Loại bỏ hoặc thay thế test

Một test có thể được xem xét loại bỏ khi hành vi không còn được hỗ trợ, test đã được thay bằng kiểm tra đáng tin cậy hơn hoặc test trùng lặp không mang lại giá trị phát hiện bổ sung. Trước khi xóa, cần kiểm tra liên kết với yêu cầu, defect lịch sử và các pipeline đang dùng tag của test.

Nếu một test không thể sửa ngay, hãy ghi nhận trạng thái và tác động. Không nên âm thầm xóa test chỉ vì nó thường xuyên thất bại hoặc làm chậm pipeline. Khi thay đổi suite, cần lưu lịch sử để nhóm hiểu vì sao phạm vi kiểm tra thay đổi.

### Quyền sở hữu và tài liệu

Mỗi suite nên có người hoặc nhóm chịu trách nhiệm về mục tiêu, tiêu chí, môi trường, dữ liệu và xử lý thất bại. Tài liệu nên mô tả:

- Mục đích và phạm vi suite.
- Quy tắc chọn test và tag được sử dụng.
- Trigger, lịch chạy và điều kiện môi trường.
- Ngưỡng đạt, điều kiện chặn và quy trình ngoại lệ.
- Nơi lưu kết quả, log và artifact.
- Người phụ trách và cách yêu cầu cập nhật.

Tài liệu cần được cập nhật khi pipeline hoặc quy tắc lựa chọn thay đổi. Một suite có tên rõ ràng nhưng không có người sở hữu và định nghĩa sẽ nhanh chóng trở thành tập test khó hiểu.

## Những sai lầm thường gặp khi phân nhóm

- **Đưa quá nhiều test vào smoke:** thời gian chạy tăng, phản hồi không còn nhanh và các lỗi môi trường làm nhiễu tín hiệu.
- **Chỉ chạy smoke trước phát hành:** không đủ bằng chứng rằng thay đổi không làm hỏng hành vi cũ hoặc thuộc tính chất lượng quan trọng.
- **Gộp mọi test vào regression:** suite phình to, khó lựa chọn theo rủi ro và khó xác định lý do một test được chạy.
- **Bỏ quên suite chuyên biệt:** nhóm chỉ kiểm tra chức năng nhưng không xác minh hiệu năng, bảo mật, tương thích hoặc phục hồi khi các thuộc tính này có yêu cầu.
- **Sao chép test giữa các suite:** cùng một hành vi có nhiều bản dễ lệch nhau và tăng chi phí sửa.
- **Gắn tag không có quy ước:** pipeline chọn thiếu hoặc chạy thừa test vì tag không nhất quán.
- **Không phân biệt test bị chặn với test thất bại:** báo cáo làm sai lệch nguyên nhân và quyết định tiếp theo.
- **Retry đến khi đạt:** che khuất flaky test và làm mất bằng chứng về lần thất bại đầu tiên.
- **Không đo thời gian và độ ổn định:** suite tăng chậm mà nhóm không nhận ra cho đến khi pipeline trở thành nút thắt.
- **Không rà soát suite sau thay đổi kiến trúc:** test không còn đại diện hoặc bỏ sót ranh giới tích hợp mới.

Để tránh các vấn đề này, nhóm nên định nghĩa mục tiêu của từng suite, thống nhất metadata, xem xét chi phí chạy và định kỳ đối chiếu test với rủi ro cũng như yêu cầu còn hiệu lực.

## Checklist thiết kế và vận hành suite

- [ ] Mỗi suite có mục tiêu, phạm vi và người sở hữu rõ ràng.
- [ ] Tiêu chí chọn test phản ánh rủi ro và giá trị phát hiện lỗi.
- [ ] Smoke suite nhỏ, nhanh, ổn định và bao phủ luồng cốt lõi.
- [ ] Regression suite có phạm vi theo tác động thay đổi và mức hồi quy.
- [ ] Bộ kiểm tra chuyên biệt gắn với thuộc tính chất lượng hoặc rủi ro cụ thể.
- [ ] Test có metadata/tag thống nhất và quy tắc lựa chọn được tài liệu hóa.
- [ ] Các suite không duy trì bản sao test case không cần thiết.
- [ ] Trigger, môi trường, dữ liệu và phụ thuộc của mỗi suite được xác định.
- [ ] Điều kiện đạt, chặn, retry và ngoại lệ được quy định rõ.
- [ ] Kết quả phân biệt Passed, Failed, Blocked, Skipped và Not run.
- [ ] Log và artifact được lưu để truy vết về revision và cấu hình.
- [ ] Thời gian chạy, flaky test và chi phí được theo dõi.
- [ ] Test lỗi thời, trùng lặp hoặc bị cách ly được rà soát định kỳ.
- [ ] Phạm vi kiểm tra thay đổi được ghi nhận để người nhận hiểu rủi ro còn lại.

## Kết luận

Smoke suite cung cấp phản hồi nhanh về khả năng hoạt động cơ bản của bản build. Regression suite bảo vệ các hành vi đã có trước tác động ngoài ý muốn của thay đổi. Bộ kiểm tra chuyên biệt đánh giá những thuộc tính chất lượng và rủi ro cần môi trường, dữ liệu hoặc chuyên môn riêng. Khi test được gắn metadata nhất quán, lựa chọn theo rủi ro và chạy ở đúng thời điểm trong CI/CD, nhóm có thể cân bằng tốc độ phản hồi với độ bao phủ. Việc theo dõi độ ổn định, thời gian chạy và quyền sở hữu giúp các suite tiếp tục đáng tin cậy khi sản phẩm phát triển.
