# Kiểm thử xác nhận sửa lỗi và kiểm thử hồi quy

## Mục tiêu học tập

Khi một lỗi được sửa, nhóm kiểm thử cần trả lời hai câu hỏi khác nhau. Thứ nhất, vấn đề đã được báo cáo có thực sự được khắc phục trong điều kiện đã tái hiện hay chưa? Thứ hai, thay đổi đó có làm hỏng chức năng hoặc quy tắc khác vốn đang hoạt động đúng hay không? Câu hỏi đầu thuộc **kiểm thử xác nhận sửa lỗi**; câu hỏi sau thuộc **kiểm thử hồi quy**.

Nếu chỉ chạy lại ca từng thất bại, nhóm có thể xác nhận bản sửa nhưng bỏ sót tác động phụ. Nếu chỉ chạy một bộ hồi quy rộng mà không kiểm tra lại đúng điều kiện của lỗi, nhóm có thể bỏ qua việc xác nhận mục tiêu sửa lỗi. Hai mục đích cần được phân biệt và phối hợp trong một lượt kiểm thử sau thay đổi.

Sau bài học, người học có thể:

- Giải thích mục đích và phân biệt kiểm thử xác nhận sửa lỗi với kiểm thử hồi quy.
- Xác định căn cứ, dữ liệu, môi trường và điều kiện cần thiết để xác nhận một defect đã được sửa.
- Phân tích ảnh hưởng của thay đổi để chọn phạm vi hồi quy theo rủi ro.
- Tổ chức lượt chạy theo thứ tự phù hợp và ghi nhận PASS, FAIL, BLOCKED hoặc NOT RUN.
- Xử lý trường hợp lỗi không tái hiện, test flaky, bản sửa chỉ khắc phục một phần hoặc hồi quy phát hiện lỗi mới.
- Liên kết lỗi, bản sửa, test case, build và bằng chứng để đưa ra quyết định đóng lỗi hoặc tiếp tục điều tra.

## 1. Hai câu hỏi sau một thay đổi

Giả sử người dùng báo rằng khi đặt lại mật khẩu, họ vẫn có thể sử dụng liên kết khôi phục lần thứ hai. Nhóm xác minh được lỗi, lập ticket và giao lập trình viên sửa. Sau khi có build mới, kiểm thử viên cần kiểm tra:

1. **Lỗi đã được sửa chưa?** Dùng liên kết khôi phục hợp lệ, hoàn tất đổi mật khẩu, sau đó thử dùng lại chính liên kết đó. Hệ thống phải từ chối lần sử dụng tiếp theo theo yêu cầu. Đây là kiểm thử xác nhận sửa lỗi.
2. **Thay đổi có ảnh hưởng chức năng liên quan không?** Kiểm tra đăng nhập bằng mật khẩu mới, mật khẩu cũ bị từ chối, liên kết hết hạn vẫn bị từ chối, yêu cầu khôi phục mới vẫn hoạt động và người dùng khác không thể dùng liên kết của tài khoản này. Đây là kiểm thử hồi quy.

Một bản sửa có thể làm ca tái hiện lỗi đạt nhưng lại khiến liên kết mới cũng bị từ chối. Khi đó mục tiêu xác nhận sửa lỗi có thể đạt trong một trường hợp, nhưng chức năng khôi phục mật khẩu vẫn có hồi quy. Vì vậy, không nên gộp hai câu hỏi thành một kết luận “đã chạy test sau sửa”.

## 2. Kiểm thử xác nhận sửa lỗi là gì?

**Kiểm thử xác nhận sửa lỗi (confirmation testing)** là hoạt động kiểm thử lại để xác nhận một defect đã được xử lý. Trong nhiều nhóm, hoạt động này còn được gọi là *retesting* hoặc kiểm thử lại lỗi. Cách gọi có thể khác nhau, nhưng mục tiêu là kiểm tra đúng hành vi đã từng sai sau khi thay đổi được đưa vào build hoặc môi trường kiểm thử.

Kiểm thử xác nhận thường bắt đầu từ báo cáo lỗi:

- Điều kiện nào làm lỗi xuất hiện?
- Các bước nào tái hiện được lỗi?
- Kết quả thực tế trước khi sửa là gì?
- Kết quả mong đợi theo yêu cầu là gì?
- Thay đổi nào được cho là xử lý nguyên nhân?
- Build, cấu hình và dữ liệu nào chứa bản sửa?

### 2.1. Xác nhận đúng lỗi, đúng điều kiện

Ca xác nhận nên tái sử dụng các điều kiện tái hiện đã được ghi nhận, hoặc giải thích rõ vì sao điều kiện được điều chỉnh. Nếu lỗi chỉ xuất hiện với tài khoản có vai trò nhân viên, không thể chỉ dùng tài khoản quản trị để kết luận lỗi đã được sửa.

Ví dụ, lỗi tính phí giao hàng chỉ xuất hiện khi giá trị hàng hóa đúng 500.000 VND. Ca xác nhận phải giữ giá trị đó, cùng điều kiện vùng giao và khuyến mãi đã được ghi trong ticket. Thay đổi dữ liệu sang 600.000 VND có thể khiến test pass mà không hề kiểm tra điểm gây lỗi.

### 2.2. So sánh kết quả mong đợi và thực tế

Expected result phải dựa trên yêu cầu, quy tắc nghiệp vụ hoặc tiêu chí đã được xác nhận. Không dùng kết quả mới của chương trình làm chuẩn một cách máy móc.

| Thành phần | Trước khi sửa | Sau khi sửa cần xác nhận |
| --- | --- | --- |
| Điều kiện | Dữ liệu và trạng thái tái hiện lỗi | Giữ nguyên hoặc ghi rõ thay đổi |
| Kết quả thực tế | Failure đã quan sát | Hành vi phù hợp với yêu cầu |
| Bằng chứng | Ticket, log, ảnh, request ID | Kết quả mới, build, dữ liệu và dấu vết thực thi |
| Kết luận | Defect có thể tái hiện | Được xác nhận đã sửa trong phạm vi đã chạy, hoặc vẫn còn lỗi |

### 2.3. Khi nào có thể đóng defect?

Chỉ nên đóng defect khi:

- Bản sửa đã có trong đúng build và môi trường cần kiểm tra.
- Ca xác nhận được thực hiện với điều kiện phù hợp.
- Kết quả thực tế đạt expected result.
- Bằng chứng được lưu và liên kết với ticket.
- Không còn điểm chưa rõ khiến kết luận vượt quá phạm vi đã kiểm tra.

Nếu lỗi không tái hiện được sau sửa nhưng điều kiện ban đầu không còn hoặc môi trường khác đáng kể, chưa đủ cơ sở để khẳng định đã khắc phục. Ghi rõ giới hạn và yêu cầu thêm thông tin hoặc môi trường phù hợp.

## 3. Kiểm thử hồi quy là gì?

**Kiểm thử hồi quy (regression testing)** là hoạt động kiểm thử sau khi có thay đổi nhằm phát hiện những tác động bất lợi đến các chức năng, quy tắc hoặc thành phần đã hoạt động trước đó. Thay đổi có thể là sửa defect, bổ sung chức năng, refactor, cập nhật thư viện, thay cấu hình, migration dữ liệu hoặc điều chỉnh hạ tầng.

Hồi quy trả lời câu hỏi: “Sau thay đổi này, những phần nào khác có thể đã bị ảnh hưởng và vẫn hoạt động đúng không?”

Một thay đổi nhỏ cũng có thể tác động rộng:

- Sửa hàm tính tổng tiền có thể ảnh hưởng giảm giá, thuế, phí giao hàng, hóa đơn và hoàn tiền.
- Thay đổi xác thực token có thể ảnh hưởng đăng nhập, đăng xuất, đổi mật khẩu, khôi phục mật khẩu và phiên đa thiết bị.
- Cập nhật schema cơ sở dữ liệu có thể ảnh hưởng truy vấn, báo cáo, job nền và tích hợp.
- Thay đổi cấu hình timeout có thể ảnh hưởng retry, trạng thái giao dịch và xử lý yêu cầu lặp.

Kiểm thử hồi quy không có nghĩa là phải chạy toàn bộ test suite sau mọi thay đổi. Nhóm cần chọn phạm vi dựa trên ảnh hưởng và rủi ro, đồng thời ghi rõ phần nào đã chạy và phần nào chưa.

## 4. Phân biệt xác nhận sửa lỗi và hồi quy

| Tiêu chí | Xác nhận sửa lỗi | Kiểm thử hồi quy |
| --- | --- | --- |
| Mục đích | Xác minh defect được báo cáo đã được khắc phục | Phát hiện tác động phụ do thay đổi |
| Câu hỏi | Lỗi cụ thể còn xuất hiện không? | Chức năng liên quan trước đây có còn đúng không? |
| Điểm xuất phát | Defect report và bước tái hiện | Phân tích ảnh hưởng của thay đổi và rủi ro |
| Phạm vi | Tập trung vào điều kiện gây lỗi và biến thể cần thiết | Bao phủ các chức năng, luồng và thành phần có thể bị ảnh hưởng |
| Ca kiểm thử | Ca tái hiện lỗi, dữ liệu và expected result tương ứng | Ca hiện có hoặc ca mới được chọn theo tác động |
| Kết quả mong muốn | Không còn failure đã báo cáo trong điều kiện xác nhận | Không xuất hiện failure mới trong phạm vi hồi quy |
| Truy vết | Defect → ca xác nhận → build → kết quả | Thay đổi → phân tích ảnh hưởng → ca hồi quy → kết quả |

Hai hoạt động bổ sung cho nhau. Một lượt chạy sau sửa có thể bao gồm cả xác nhận và hồi quy, nhưng cần phân loại rõ mục đích của từng ca để báo cáo không gây hiểu nhầm.

## 5. Quy trình một lượt kiểm thử sau sửa lỗi

Một quy trình thực tế có thể gồm các bước sau:

### Bước 1: Tiếp nhận bản sửa và thông tin thay đổi

Xác định ticket, mô tả defect, nguyên nhân đã biết, commit hoặc phiên bản chứa bản sửa, thành phần thay đổi và ghi chú của lập trình viên. Không bắt đầu kiểm thử trên build chưa có bản sửa hoặc không xác định được phiên bản.

### Bước 2: Kiểm tra điều kiện sẵn sàng

Xác minh build được triển khai đúng môi trường, cấu hình và dịch vụ phụ thuộc hoạt động, dữ liệu cần thiết có thể chuẩn bị và tài khoản có đúng quyền. Nếu môi trường chưa sẵn sàng, ghi BLOCKED thay vì suy ra kết quả của phần mềm.

### Bước 3: Chạy kiểm thử xác nhận

Thực hiện ca tái hiện defect và các biến thể cần thiết. So sánh với expected result. Nếu vẫn FAIL, lưu bằng chứng và chuyển lại cho nhóm xử lý. Nếu PASS, ghi rõ đã xác nhận trong điều kiện nào.

### Bước 4: Phân tích ảnh hưởng

Xem thành phần được sửa, hợp đồng, dữ liệu, luồng gọi, trạng thái và các chức năng phụ thuộc. Xác định vùng có thể bị ảnh hưởng trực tiếp hoặc gián tiếp. Tham khảo lịch sử lỗi và rủi ro của chức năng.

### Bước 5: Chọn và chạy kiểm thử hồi quy

Chọn ca theo mức rủi ro, độ gần với phần thay đổi, mức độ quan trọng của nghiệp vụ và nguồn lực. Có thể bắt đầu bằng smoke test, tiếp theo là nhóm ca tập trung, rồi mở rộng đến bộ hồi quy lớn hơn khi cần.

### Bước 6: Điều tra kết quả và phân loại vấn đề

Nếu ca hồi quy FAIL, xác minh có phải failure mới do bản sửa, lỗi đã tồn tại từ trước, lỗi môi trường hay test script sai. Liên kết ticket mới hoặc ticket liên quan; không tự động gán mọi failure cho commit vừa thay đổi.

### Bước 7: Tổng hợp và quyết định

Ghi kết quả xác nhận, kết quả hồi quy, ca bị chặn, rủi ro chưa kiểm tra và giới hạn. Đề xuất đóng defect, tiếp tục sửa, mở defect mới hoặc hoãn quyết định phát hành theo quy trình của nhóm.

## 6. Chọn phạm vi hồi quy theo ảnh hưởng và rủi ro

Chạy càng nhiều test không tự động tạo ra quyết định tốt hơn. Bộ hồi quy cần tập trung vào những vùng có khả năng bị tác động và hậu quả nếu sai.

### 6.1. Phân tích tác động của thay đổi

Bắt đầu từ:

- File, module, service hoặc cấu hình được thay đổi.
- Hàm, API, schema, sự kiện hoặc hợp đồng bị ảnh hưởng.
- Thành phần gọi vào và phụ thuộc được gọi ra.
- Luồng nghiệp vụ sử dụng thành phần đó.
- Dữ liệu và trạng thái có thể bị thay đổi.
- Vai trò hoặc quyền liên quan.
- Tích hợp bên ngoài và job nền.

Ví dụ, thay đổi hàm tính tổng tiền có thể ảnh hưởng giỏ hàng, xác nhận đơn, thanh toán, hóa đơn, hoàn tiền và báo cáo doanh thu. Chỉ chạy lại ca của hàm tính tổng là chưa đủ nếu thay đổi có thể ảnh hưởng cách các thành phần sử dụng kết quả.

### 6.2. Phân loại vùng ảnh hưởng

| Vùng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Trực tiếp | Thành phần hoặc quy tắc được sửa | Hàm tính phí giao hàng |
| Gần kề | Thành phần trao đổi dữ liệu trực tiếp với phần sửa | Dịch vụ tạo đơn nhận phí giao hàng |
| Theo luồng nghiệp vụ | Chức năng đầu-cuối có sử dụng kết quả thay đổi | Khách hàng xác nhận đơn và xem tổng tiền |
| Rủi ro rộng | Chức năng quan trọng có thể bị ảnh hưởng gián tiếp | Hóa đơn, hoàn tiền, báo cáo và đối soát |
| Ngoài phạm vi hiện tại | Chưa có bằng chứng cho thấy liên quan hoặc không đủ nguồn lực kiểm tra | Chức năng khác không dùng dữ liệu hoặc thành phần đã thay đổi |

Việc xếp vùng ảnh hưởng là giả thuyết có căn cứ, không phải bảo đảm tuyệt đối. Nếu kiến trúc hoặc phụ thuộc chưa rõ, nên mở rộng phạm vi hoặc ghi nhận rủi ro.

### 6.3. Ưu tiên theo rủi ro

Đánh giá ít nhất các yếu tố:

- Mức độ ảnh hưởng nếu chức năng sai.
- Khả năng thay đổi gây tác động đến chức năng đó.
- Tần suất sử dụng và phạm vi người dùng.
- Lịch sử lỗi ở khu vực liên quan.
- Độ phức tạp và số lượng phụ thuộc.
- Khả năng phát hiện và khôi phục khi có lỗi.
- Nghĩa vụ về tài chính, bảo mật, dữ liệu hoặc tuân thủ.

Một lỗi ở màn hình ít dùng có thể vẫn ưu tiên cao nếu nó làm lộ dữ liệu nhạy cảm. Một thay đổi trong logic tính tiền thường cần kiểm tra rộng hơn một thay đổi chỉ sửa nội dung trợ giúp. Mức ưu tiên cần được giải thích theo bối cảnh, không chỉ dựa vào một điểm số.

### 6.4. Chọn phạm vi theo nhiều lớp

Có thể tổ chức hồi quy theo lớp:

1. **Smoke test:** kiểm tra nhanh các luồng cốt lõi để biết build và môi trường có đủ điều kiện cho kiểm thử sâu hơn không.
2. **Hồi quy tập trung:** kiểm tra thành phần, API, quy tắc và luồng gần với thay đổi.
3. **Hồi quy mở rộng:** kiểm tra các luồng nghiệp vụ và tích hợp có rủi ro gián tiếp.
4. **Hồi quy toàn bộ hoặc gần toàn bộ:** dùng khi thay đổi rộng, rủi ro cao, trước mốc phát hành quan trọng hoặc khi chính sách yêu cầu.

Smoke test không thay thế xác nhận sửa lỗi. Nó chỉ cho biết những luồng cơ bản có hoạt động đủ để tiếp tục hay không. Cũng không nên gọi một bộ test là “full regression” nếu có nhiều phần bị bỏ qua mà không ghi nhận.

## 7. Ví dụ xuyên suốt: sửa lỗi tính phí giao hàng

Giả sử yêu cầu nghiệp vụ quy định:

- Đơn hàng hợp lệ trong vùng giao tiêu chuẩn có giá trị hàng hóa từ 500.000 VND trở lên được miễn phí giao hàng.
- Đơn dưới ngưỡng phải trả phí 30.000 VND.
- Mã giảm giá không làm thay đổi giá trị dùng để xét ngưỡng trong ví dụ này.

Ticket DEF-241 ghi nhận rằng đơn có giá trị đúng 500.000 VND vẫn bị tính phí 30.000 VND. Lỗi được tái hiện trên build 3.2.0.

### 7.1. Kiểm thử xác nhận

Ca xác nhận cần giữ các điều kiện của lỗi:

| Trường | Giá trị |
| --- | --- |
| Test ID | CONF-SHIP-01 |
| Defect | DEF-241 |
| Build trước sửa | 3.2.0 |
| Build có bản sửa | 3.2.1 |
| Giá trị hàng hóa | 500.000 VND |
| Vùng giao | Tiêu chuẩn |
| Khuyến mãi | Không dùng |
| Mong đợi | Phí giao hàng 0 VND |
| Thực tế trước sửa | 30.000 VND |
| Thực tế sau sửa cần đạt | 0 VND |

Sau khi chạy trên build 3.2.1, nếu phí là 0 VND và các điều kiện được ghi nhận đầy đủ, ca xác nhận đạt trong phạm vi đó.

### 7.2. Kiểm thử hồi quy

Phân tích ảnh hưởng cho thấy logic phí được gọi khi tính tổng giỏ hàng và xác nhận đơn. Chọn các ca:

| Test ID | Trường hợp | Mong đợi |
| --- | --- | --- |
| REG-SHIP-01 | Đơn 499.999 VND | Phí 30.000 VND |
| REG-SHIP-02 | Đơn 500.000 VND | Phí 0 VND |
| REG-SHIP-03 | Đơn 500.001 VND | Phí 0 VND |
| REG-SHIP-04 | Đơn thuộc vùng giao khác | Áp dụng chính sách của vùng đó |
| REG-CART-01 | Cập nhật số lượng làm tổng tiền xuống dưới ngưỡng | Phí được tính lại đúng |
| REG-CART-02 | Cập nhật số lượng làm tổng tiền đạt ngưỡng | Phí được tính lại đúng |
| REG-ORDER-01 | Xem lại tổng tiền ở bước xác nhận | Tổng tiền và phí khớp với quy tắc |
| REG-ORDER-02 | Tải lại trang hoặc gửi lại yêu cầu | Không giữ phí cũ hoặc tạo đơn trùng |

CONF-SHIP-01 xác nhận lỗi cụ thể. Các ca REG kiểm tra vùng liên quan và những hành vi có thể bị tác động. Nếu chỉ chạy CONF-SHIP-01, nhóm chưa có bằng chứng về cập nhật giỏ hàng hoặc vùng giao khác.

### 7.3. Diễn giải kết quả

| Xác nhận DEF-241 | Hồi quy | Diễn giải |
| --- | --- | --- |
| PASS | PASS | Có bằng chứng lỗi cụ thể đã được sửa và các ca hồi quy đã chạy đều đạt trong phạm vi đã chọn |
| FAIL | PASS | Lỗi được báo cáo vẫn còn; không đóng DEF-241 dù các ca khác đạt |
| PASS | FAIL | Lỗi cụ thể có thể đã được sửa nhưng thay đổi tạo hoặc làm lộ failure khác; cần điều tra hồi quy |
| BLOCKED | PASS | Chưa thể xác nhận defect; các ca hồi quy đạt không thay thế được ca xác nhận bị chặn |
| PASS | BLOCKED | Đã xác nhận lỗi cụ thể; còn rủi ro do phạm vi hồi quy chưa thực hiện |

Kết luận cần nêu rõ phạm vi và build. Không viết “đã kiểm thử toàn bộ chức năng giao hàng” nếu chỉ chạy các ca trên.

## 8. Xác nhận sửa lỗi ở các cấp độ khác nhau

Ca xác nhận có thể chạy ở cấp độ phù hợp với nơi defect xuất hiện:

| Cấp độ | Cách xác nhận | Ví dụ |
| --- | --- | --- |
| Thành phần | Gọi hàm hoặc kiểm tra module với dữ liệu tái hiện | Hàm tính phí trả 0 tại ngưỡng |
| Tích hợp thành phần | Kiểm tra trao đổi giữa các module | Cart Service nhận phí mới và tính tổng đúng |
| API | Gửi request đến endpoint và kiểm tra response/trạng thái | API báo phí 0 và lưu đúng tổng đơn |
| Hệ thống | Thực hiện luồng qua giao diện hoặc hệ thống hoàn chỉnh | Người dùng thấy đúng tổng tiền trước khi xác nhận |
| Tích hợp hệ thống | Kiểm tra tương tác với dịch vụ ngoài | Dịch vụ giao hàng nhận đúng giá trị và vùng |
| Chấp nhận | Xác nhận theo tiêu chí nghiệp vụ | Đại diện nghiệp vụ xác nhận chính sách tính phí được đáp ứng |

Nếu defect được phát hiện ở UI nhưng nguyên nhân nằm trong API, có thể cần xác nhận ở API và cả luồng UI. Chọn cấp độ dựa trên điều kiện gây lỗi và rủi ro, không chỉ dựa vào nơi người dùng nhìn thấy triệu chứng.

## 9. Khi xác nhận không đạt hoặc không tái hiện được

### 9.1. Lỗi vẫn xuất hiện

Nếu ca xác nhận vẫn FAIL:

1. Kiểm tra đúng build và bản sửa đã được triển khai chưa.
2. Xác minh dữ liệu và tiền điều kiện giống ticket ban đầu.
3. Kiểm tra expected result và cách đo có đúng không.
4. Lưu kết quả thực tế và bằng chứng.
5. Cập nhật ticket với build, bước tái hiện và khác biệt sau sửa.
6. Chuyển lại nhóm xử lý; không đóng defect.

Nếu lỗi chỉ còn ở một biến thể, ghi rõ phần nào đã đạt và phần nào vẫn lỗi. Không đánh dấu toàn bộ defect là đã sửa chỉ vì một trường hợp đơn giản pass.

### 9.2. Không tái hiện được

Có thể do dữ liệu đã thay đổi, môi trường không giống, defect phụ thuộc thời gian hoặc lỗi chỉ xuất hiện không thường xuyên. Khi đó:

- Giữ lại bằng chứng ban đầu.
- So sánh build, cấu hình, dữ liệu và phụ thuộc.
- Kiểm tra log/trace lịch sử nếu có và được phép.
- Thử lại trong điều kiện kiểm soát hoặc dùng dữ liệu tương đương.
- Ghi trạng thái chưa xác minh nếu chưa đủ bằng chứng.

Không tái hiện được là một kết quả điều tra, không tự động chứng minh lỗi đã được sửa.

### 9.3. Test xác nhận không ổn định

Nếu cùng điều kiện nhưng ca lúc PASS, lúc FAIL, hãy xem xét:

- Dữ liệu hoặc trạng thái dùng chung.
- Phụ thuộc bên ngoài không ổn định.
- Đồng hồ, múi giờ hoặc timeout.
- Race condition hoặc thao tác đồng thời.
- Test script có chờ không đủ hoặc assertion không chính xác.
- Môi trường và build không đồng nhất.

Ghi số lần chạy và điều kiện. Không retry cho đến khi có một lần PASS rồi bỏ qua các lần FAIL.

## 10. Khi kiểm thử hồi quy phát hiện lỗi mới

Hồi quy có thể phát hiện failure do bản sửa, nhưng cũng có thể làm lộ defect cũ hoặc vấn đề môi trường.

Khi một ca hồi quy FAIL:

1. Xác nhận ca đã đạt trước thay đổi hay chưa, nếu có dữ liệu lịch sử.
2. Kiểm tra phiên bản, dữ liệu, cấu hình và điều kiện chạy hiện tại.
3. Tìm mối liên hệ với thành phần hoặc hợp đồng vừa thay đổi.
4. Tái hiện có kiểm soát và lưu bằng chứng.
5. Tạo defect mới hoặc liên kết với defect hiện tại theo quy ước.
6. Đánh giá mức ảnh hưởng và cập nhật phạm vi hồi quy.

Không nên tự động quy lỗi cho lập trình viên hoặc commit mới chỉ vì failure xuất hiện sau deploy. Tương quan thời gian là một đầu mối điều tra, chưa phải bằng chứng nguyên nhân.

### 10.1. Phân biệt lỗi mới và lỗi đã tồn tại

Nếu có kết quả của build trước, so sánh cùng test, dữ liệu và môi trường. Nếu build cũ cũng FAIL, có thể đó là defect đã tồn tại hoặc thay đổi môi trường. Nếu build cũ PASS và build mới FAIL trong điều kiện tương đương, khả năng hồi quy tăng lên nhưng vẫn cần điều tra.

## 11. Tổ chức thứ tự chạy

Thứ tự chạy phụ thuộc vào chi phí, độ ổn định và mức rủi ro. Một trình tự tham khảo:

1. **Xác minh build và môi trường:** xác nhận đúng artifact, cấu hình và dữ liệu.
2. **Smoke test:** kiểm tra các luồng tối thiểu để tránh chạy bộ test sâu trên build hỏng.
3. **Xác nhận sửa lỗi:** chạy ca tái hiện defect và các biến thể liên quan trực tiếp.
4. **Hồi quy tập trung:** chạy test cho thành phần, API và luồng gần với thay đổi.
5. **Hồi quy mở rộng:** kiểm tra các vùng có rủi ro gián tiếp hoặc nghiệp vụ quan trọng.
6. **Kiểm thử chấp nhận hoặc kiểm tra cuối:** thực hiện khi phạm vi phát hành yêu cầu.
7. **Tổng hợp:** cập nhật kết quả, phần bị chặn, defect mới và rủi ro còn lại.

Với lỗi nghiêm trọng hoặc bản sửa khẩn cấp, nhóm có thể điều chỉnh thứ tự để nhanh chóng xác minh luồng quan trọng nhất. Mọi thay đổi về phạm vi cần được ghi lại để người ra quyết định hiểu phần nào đã có bằng chứng.

## 12. Chuẩn bị môi trường và dữ liệu cho lượt chạy

Một lượt chạy sau sửa chỉ có ý nghĩa nếu nhóm biết mình đang kiểm tra bản nào trong điều kiện nào.

### 12.1. Phiên bản và cấu hình

Ghi nhận:

- Build hoặc commit chứa bản sửa.
- Môi trường thực thi.
- Feature flag và cấu hình liên quan.
- Phiên bản dịch vụ phụ thuộc.
- Schema hoặc migration đã áp dụng.
- Trạng thái pipeline và artifact được triển khai.

Không chạy test trên một build rồi liên kết kết quả với build khác.

### 12.2. Dữ liệu

Chuẩn bị dữ liệu có thể tái lập, bao gồm:

- Tài khoản và vai trò phù hợp.
- Trạng thái ban đầu cần thiết.
- Giá trị gây lỗi và các giá trị lân cận.
- Dữ liệu cho các luồng liên quan.
- Mã giao dịch hoặc ID duy nhất để truy vết.
- Dữ liệu sạch để chạy hồi quy mà không phụ thuộc ca trước.

Với giao dịch thanh toán, email hoặc thông báo, ưu tiên sandbox và dữ liệu thử. Không tạo tác động thật không cần thiết chỉ để xác nhận bản sửa.

### 12.3. Cô lập và dọn dẹp

Nếu các ca chạy song song, đảm bảo chúng không cùng sửa một đơn hàng, tài khoản hoặc giao dịch. Dùng fixture riêng, mã duy nhất hoặc cơ chế cấp phát dữ liệu. Sau chạy, dọn dẹp theo quy trình và ghi lại trạng thái nếu dữ liệu cần giữ làm bằng chứng.

## 13. Tự động hóa kiểm thử xác nhận và hồi quy

Tự động hóa đặc biệt hữu ích cho các ca xác nhận và hồi quy được chạy thường xuyên, có dữ liệu và expected result ổn định.

### 13.1. Ca xác nhận có thể trở thành hồi quy tự động

Sau khi defect được sửa và ca xác nhận đạt, cân nhắc đưa ca đó vào bộ hồi quy. Điều này giúp kiểm tra lỗi không quay lại trong các thay đổi sau. Trước khi thêm, đảm bảo:

- Ca có thể tái lập ổn định.
- Expected result có căn cứ độc lập.
- Dữ liệu được tạo và dọn dẹp rõ ràng.
- Assertion kiểm tra đúng hành vi và trạng thái.
- Không phụ thuộc vào thứ tự chạy hoặc dữ liệu dùng chung.

### 13.2. Chọn mức tự động hóa phù hợp

| Loại ca | Cách tự động hóa thường phù hợp |
| --- | --- |
| Logic tính toán có đầu vào/đầu ra rõ | Unit hoặc component test |
| Hợp đồng API | API test hoặc contract test |
| Luồng qua nhiều service | Integration hoặc system test |
| Hành trình người dùng quan trọng | Một số end-to-end test có chọn lọc |
| Quan sát trải nghiệm khó mô tả bằng assertion | Kiểm thử thủ công bổ sung |

Không cần tự động hóa mọi trường hợp ở tầng giao diện nếu có thể kiểm tra logic ở tầng thấp hơn và chỉ giữ một số ca đầu-cuối đại diện. Điều này giúp giảm thời gian chạy và chi phí bảo trì.

### 13.3. Quản lý flaky test

Một test không ổn định có thể làm nhóm mất niềm tin vào bộ hồi quy. Cần phân loại nguyên nhân, theo dõi tỷ lệ flaky, sửa dữ liệu/môi trường/script và không che giấu bằng cách retry vô hạn. Nếu phải tạm vô hiệu hóa test, ghi lý do, người phụ trách và kế hoạch khôi phục.

### 13.4. Duy trì bộ hồi quy

Bộ test cần được rà soát khi yêu cầu thay đổi hoặc chức năng bị loại bỏ:

- Loại ca trùng lặp nhưng vẫn giữ độ bao phủ rủi ro cần thiết.
- Cập nhật expected result theo yêu cầu mới đã xác nhận.
- Sửa dữ liệu và fixture lỗi thời.
- Đánh dấu ca không còn phù hợp thay vì để chúng chạy âm thầm.
- Bổ sung test cho defect đã xảy ra và rủi ro mới được nhận diện.
- Theo dõi thời gian chạy và độ ổn định của từng nhóm.

## 14. Kết quả lượt chạy và quyết định sau kiểm thử

Nên báo cáo tách bạch kết quả xác nhận và hồi quy:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| PASS | Ca đạt expected result trong điều kiện đã chạy | Lưu bằng chứng và tiếp tục phạm vi |
| FAIL | Có sai lệch được quan sát | Tạo/cập nhật defect, điều tra và đánh giá ảnh hưởng |
| BLOCKED | Không thể đánh giá do môi trường, dữ liệu hoặc phụ thuộc | Khắc phục điều kiện chặn rồi lên lịch chạy lại |
| NOT RUN | Chưa thực hiện | Ghi lý do và rủi ro chưa có bằng chứng |

### 14.1. Bảng quyết định ví dụ

| Xác nhận sửa lỗi | Hồi quy | Cách diễn giải |
| --- | --- | --- |
| PASS | PASS | Có bằng chứng xác nhận lỗi và phạm vi hồi quy đã chọn đều đạt |
| FAIL | PASS | Defect gốc chưa được xác nhận là đã sửa |
| PASS | FAIL | Bản sửa có thể đạt mục tiêu cụ thể nhưng còn failure khác cần xử lý |
| BLOCKED | PASS | Chưa thể đóng defect vì ca xác nhận chưa đánh giá được |
| PASS | BLOCKED | Defect cụ thể đạt nhưng còn rủi ro hồi quy chưa kiểm tra |
| FAIL | FAIL | Cần điều tra cả defect gốc và các failure trong phạm vi liên quan |

### 14.2. Tiêu chí đóng lỗi và tiêu chí phát hành

Đóng một defect và quyết định phát hành là hai quyết định liên quan nhưng không đồng nhất. Defect có thể được xác nhận đã sửa trong phạm vi cụ thể, trong khi còn một số ca hồi quy bị BLOCKED. Ngược lại, một defect ít ảnh hưởng có thể được chấp nhận tồn tại tạm thời theo quyết định rủi ro của người có thẩm quyền, dù chưa được sửa.

Báo cáo cần phân biệt:

- Defect đã xác nhận sửa.
- Defect còn mở hoặc tái xuất hiện.
- Failure mới phát hiện qua hồi quy.
- Ca bị chặn hoặc chưa chạy.
- Rủi ro được chấp nhận và người ra quyết định.
- Giới hạn của phạm vi kiểm thử.

## 15. Mẫu kế hoạch lượt chạy sau sửa

Có thể dùng mẫu sau để lập kế hoạch hoặc ghi nhận kết quả:

~~~
Mã lượt chạy:
Mục tiêu:
Defect / change liên quan:
Build / commit:
Môi trường và cấu hình:

PHẦN A — XÁC NHẬN SỬA LỖI
- Điều kiện tái hiện ban đầu:
- Test ID:
- Dữ liệu:
- Expected result:
- Actual result:
- Trạng thái:
- Bằng chứng:

PHẦN B — KIỂM THỬ HỒI QUY
- Phân tích ảnh hưởng:
- Vùng rủi ro:
- Test suite / Test ID được chọn:
- Phần bị loại trừ và lý do:
- Kết quả từng ca:
- Defect mới / ticket liên quan:

Kết luận:
- Defect gốc:
- Hồi quy:
- BLOCKED / NOT RUN:
- Rủi ro còn lại:
- Người xác nhận / quyết định:
~~~

Mẫu này giúp người đọc không nhầm một lượt chạy chỉ xác nhận lỗi với một lượt đã kiểm tra hồi quy. Khi dự án có công cụ quản lý test, có thể lưu các trường tương đương trong test run và liên kết ticket thay vì tạo tài liệu riêng.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ chạy lại ca lỗi và gọi đó là hồi quy | Bỏ sót tác động đến chức năng liên quan | Phân tích ảnh hưởng và chọn ca hồi quy |
| Chạy bộ hồi quy nhưng quên ca tái hiện lỗi | Không có bằng chứng lỗi cụ thể đã được sửa | Đánh dấu riêng ca xác nhận và kết quả |
| Thay dữ liệu tái hiện bằng dữ liệu dễ pass | Có thể che khuất defect | Giữ điều kiện ban đầu hoặc giải thích thay đổi |
| Chạy trên build không xác định | Không biết bản sửa đã được kiểm tra chưa | Ghi build, commit và môi trường |
| Đóng lỗi sau một lần PASS không tái lập | Kết luận thiếu độ tin cậy | Lưu bằng chứng và kiểm tra điều kiện cần thiết |
| Xem timeout là thanh toán thất bại | Có thể tạo giao dịch trùng | Đối soát trạng thái trước khi retry |
| Chạy mọi test mà không phân tích rủi ro | Tốn thời gian, khó diễn giải kết quả | Chọn phạm vi theo tác động và mức rủi ro |
| Bỏ qua test BLOCKED | Báo cáo bao phủ cao hơn thực tế | Công khai phần chưa kiểm tra và lý do |
| Retry đến khi PASS rồi bỏ các lần FAIL | Che giấu flaky test hoặc lỗi không ổn định | Ghi mọi lần chạy và điều tra tính ổn định |
| Gán mọi failure mới cho bản sửa | Tạo kết luận nguyên nhân thiếu căn cứ | So sánh build, dữ liệu, môi trường và lịch sử |

## 17. Checklist trước khi kết thúc lượt chạy

1. **Bản sửa:** Đúng build và commit chứa thay đổi đã được triển khai chưa?
2. **Điều kiện:** Ca xác nhận có tái hiện đúng điều kiện của defect không?
3. **Oracle:** Expected result có căn cứ và được xác nhận không?
4. **Xác nhận:** Ca lỗi gốc và các biến thể cần thiết đã chạy chưa?
5. **Ảnh hưởng:** Đã phân tích thành phần, API, dữ liệu, trạng thái và luồng liên quan chưa?
6. **Hồi quy:** Các ca được chọn có đại diện cho rủi ro chính không?
7. **Môi trường:** Build, cấu hình, phụ thuộc và dữ liệu có được ghi nhận không?
8. **Kết quả:** PASS, FAIL, BLOCKED và NOT RUN có được phân biệt không?
9. **Failure mới:** Đã xác minh và liên kết ticket phù hợp chưa?
10. **Bằng chứng:** Có thể truy vết từ defect đến test run và kết quả không?
11. **Giới hạn:** Ca bị chặn, vùng chưa chạy và rủi ro còn lại đã được nêu chưa?
12. **Quyết định:** Đóng lỗi hoặc đề xuất phát hành có người chịu trách nhiệm và căn cứ không?

## 18. Bài tập tự kiểm tra

Một ứng dụng ngân hàng giả lập có defect: sau khi người dùng đổi mã PIN thành công, mã PIN cũ vẫn có thể dùng để xác thực tại một chức năng khác. Nhóm phát triển sửa logic cập nhật thông tin xác thực. Build mới đã được triển khai lên môi trường test.

Hãy xác định ca nào là xác nhận sửa lỗi và ca nào là hồi quy; nêu bằng chứng cần thu thập.

**Tình huống A.** Đổi PIN mới, sau đó dùng PIN cũ để xác thực lại đúng chức năng đã tái hiện lỗi.

**Tình huống B.** Dùng PIN mới đăng nhập và xác thực thành công ở các chức năng được hỗ trợ.

**Tình huống C.** Thử PIN sai, tài khoản bị khóa theo chính sách sau số lần thất bại quy định.

**Tình huống D.** Khôi phục tài khoản bằng quy trình khác và xác minh trạng thái PIN sau khôi phục.

**Tình huống E.** Test xác nhận bị BLOCKED vì môi trường test không đồng bộ dịch vụ xác thực; các test hồi quy khác đều PASS.

<details>
<summary>Gợi ý đáp án</summary>

- **A — Xác nhận sửa lỗi.** Đây là điều kiện trực tiếp tái hiện defect. Kỳ vọng: PIN cũ bị từ chối sau khi đổi PIN thành công; cần ghi tài khoản test, build, trạng thái trước/sau và kết quả xác thực.
- **B — Hồi quy.** Xác minh PIN mới vẫn hoạt động ở các chức năng liên quan, tránh bản sửa vô tình khóa mọi xác thực.
- **C — Hồi quy.** Xác minh quy tắc xử lý PIN sai và khóa tài khoản không bị ảnh hưởng.
- **D — Hồi quy.** Kiểm tra quy trình khôi phục tài khoản và trạng thái thông tin xác thực sau thay đổi.
- **E — Chưa thể kết luận defect đã sửa.** Hồi quy khác đạt không thay thế ca xác nhận bị BLOCKED. Cần khắc phục đồng bộ môi trường rồi chạy lại ca A; báo cáo phải giữ rõ phần chưa được xác minh.

</details>

## Ghi nhớ

Kiểm thử xác nhận sửa lỗi tập trung vào việc defect cụ thể đã được khắc phục trong điều kiện tái hiện hay chưa. Kiểm thử hồi quy xem xét những chức năng và quy tắc khác có bị ảnh hưởng bởi thay đổi hay không. Hãy phân biệt hai mục đích trong kế hoạch và báo cáo; giữ dữ liệu, build và expected result có thể truy vết; chọn phạm vi hồi quy theo phân tích ảnh hưởng và rủi ro. Một lượt chạy đáng tin cậy phải thể hiện rõ ca nào đạt, ca nào thất bại, ca nào bị chặn và phần nào vẫn chưa có bằng chứng.
