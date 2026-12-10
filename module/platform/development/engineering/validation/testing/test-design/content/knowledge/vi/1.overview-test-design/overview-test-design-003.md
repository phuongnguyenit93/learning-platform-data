# Phân biệt test condition, test scenario, test case và test procedure

## Mục tiêu học tập

Sau bài học, bạn có thể phân biệt bốn khái niệm thường xuất hiện trong hoạt động thiết kế kiểm thử, biết mỗi khái niệm trả lời câu hỏi nào, và chuyển một yêu cầu nghiệp vụ thành các điều kiện, kịch bản, ca kiểm thử cùng thủ tục thực thi có liên kết truy vết.

## Vì sao cần phân biệt?

Khi đọc một yêu cầu, nhóm kiểm thử thường phải trả lời bốn câu hỏi nối tiếp nhau:

1. **Cần kiểm tra khía cạnh nào?** Đây là phạm vi của *test condition*.
2. **Tình huống nghiệp vụ nào sẽ đưa khía cạnh đó vào kiểm tra?** Đây là *test scenario*.
3. **Với trạng thái ban đầu và dữ liệu cụ thể nào, hệ thống phải cho kết quả gì?** Đây là *test case*.
4. **Người kiểm thử cần thực hiện các thao tác theo thứ tự nào để chạy ca đó?** Đây là *test procedure*.

Nếu gộp cả bốn thành một danh sách bước thao tác, nhóm dễ bỏ sót phạm vi nghiệp vụ, dùng dữ liệu không đại diện, hoặc không biết một ca kiểm thử đang chứng minh yêu cầu nào. Nếu chỉ ghi các tình huống chung chung, người khác cũng khó thực thi và xác nhận kết quả một cách nhất quán.

Bốn khái niệm có liên quan nhưng không đồng nghĩa. Chúng tạo thành một chuỗi từ phạm vi cần kiểm tra đến cách thực thi. Trong thực tế, quan hệ có thể là một-nhiều: một điều kiện có nhiều kịch bản; một kịch bản có nhiều ca với dữ liệu khác nhau; một thủ tục có thể được tái sử dụng để chạy nhiều ca.

## 1. Test condition — điều kiện kiểm thử

**Test condition** là một khía cạnh có thể kiểm thử của sản phẩm, yêu cầu, quy tắc nghiệp vụ hoặc rủi ro. Nó xác định *điều gì cần được kiểm tra*, nhưng chưa nhất thiết mô tả một luồng thao tác hay bộ dữ liệu cụ thể.

Ví dụ, với chức năng áp dụng mã giảm giá, các điều kiện kiểm thử có thể là:

- Chỉ thành viên đang hoạt động mới đủ điều kiện dùng mã.
- Mã phải còn hiệu lực tại thời điểm áp dụng.
- Giá trị đơn hàng phải đạt ngưỡng tối thiểu.
- Mức giảm được tính đúng tỷ lệ và không vượt quá mức trần.
- Không thể đồng thời áp dụng hai chương trình giảm giá không được phép kết hợp.
- Phí vận chuyển không được tính vào giá trị dùng để xét ngưỡng, nếu quy tắc nghiệp vụ quy định như vậy.

Một điều kiện tốt phải có căn cứ từ yêu cầu hoặc rủi ro đã xác định, có thể kiểm tra được và đủ rõ để thiết kế tiếp. Câu “kiểm tra mã giảm giá” quá rộng; câu “xác minh mã chỉ được áp dụng khi thành viên đang hoạt động và mã chưa hết hạn” thể hiện rõ hơn khía cạnh cần kiểm tra.

Điều kiện kiểm thử thường được ghi thành mục có mã định danh, chẳng hạn **COND-COUPON-ELIGIBILITY**, kèm liên kết tới yêu cầu nguồn. Mã giúp nhóm theo dõi điều kiện đó đã được bao phủ bởi kịch bản và ca nào.

## 2. Test scenario — kịch bản kiểm thử

**Test scenario** mô tả một tình huống hoặc luồng nghiệp vụ ở mức khái quát để kiểm tra một hay nhiều điều kiện. Nó trả lời câu hỏi *trong hoàn cảnh nào, người dùng hoặc hệ thống đang cố thực hiện việc gì?*

Ví dụ cho điều kiện “giá trị đơn hàng phải đạt ngưỡng tối thiểu”:

- Thành viên có mã hợp lệ áp dụng mã cho đơn hàng có giá trị thấp hơn ngưỡng.
- Thành viên có mã hợp lệ áp dụng mã cho đơn hàng đúng bằng ngưỡng.
- Thành viên có mã hợp lệ áp dụng mã cho đơn hàng cao hơn ngưỡng.

Các kịch bản trên mô tả những hoàn cảnh cần khảo sát. Chúng chưa chỉ rõ chính xác giá trị đầu vào, trạng thái dữ liệu, thông báo mong đợi hoặc cách thực hiện. Những chi tiết đó sẽ được xác định khi thiết kế ca kiểm thử.

Một kịch bản có thể bao phủ nhiều điều kiện. Chẳng hạn, kịch bản “thành viên áp dụng mã khi đơn hàng đã có một ưu đãi khác” vừa kiểm tra điều kiện đủ tư cách thành viên, hiệu lực mã, vừa kiểm tra quy tắc không kết hợp ưu đãi. Ngược lại, một điều kiện như “mã còn hiệu lực” có thể xuất hiện trong nhiều kịch bản với các hoàn cảnh khác nhau.

Kịch bản nên được viết bằng ngôn ngữ nghiệp vụ, nêu rõ vai trò hoặc trạng thái liên quan và mục tiêu cần kiểm tra. Tránh biến kịch bản thành danh sách thao tác chi tiết; đó là phần của ca và thủ tục kiểm thử.

## 3. Test case — ca kiểm thử

**Test case** là đặc tả có thể thực thi để xác minh một hoặc nhiều điều kiện trong một tình huống cụ thể. Một ca phải đủ thông tin để người khác biết trạng thái ban đầu, dữ liệu cần dùng, hành động cần kiểm tra và kết quả mong đợi.

Một ca kiểm thử thường có các thành phần sau:

| Thành phần | Nội dung cần ghi |
|---|---|
| ID và tên ca | Mã duy nhất và mục tiêu ngắn gọn, ví dụ **TC-COUPON-THRESHOLD-01**. |
| Liên kết truy vết | Yêu cầu, quy tắc, test condition và test scenario liên quan. |
| Tiền điều kiện | Trạng thái hệ thống, tài khoản, dữ liệu hoặc quyền cần có trước khi chạy. |
| Dữ liệu đầu vào | Giá trị cụ thể, gồm cả dữ liệu liên quan như trạng thái thành viên, mã và giá trị đơn hàng. |
| Bước hoặc tham chiếu thực thi | Hành động cần thực hiện hoặc mã thủ tục kiểm thử sẽ dùng. |
| Kết quả mong đợi | Kết quả có thể quan sát và xác nhận, gồm giá trị, trạng thái, thông báo hoặc thay đổi dữ liệu. |
| Mức ưu tiên/rủi ro | Mức độ quan trọng để sắp xếp thứ tự thực thi. |

Điểm cốt lõi của ca kiểm thử là **đầu vào và kết quả mong đợi phải đủ cụ thể để đánh giá đạt hay không đạt**. “Hệ thống xử lý đúng” không phải kết quả mong đợi có thể xác minh. “Mã được chấp nhận và khoản giảm hiển thị là 50.000 đồng trước khi tính phí vận chuyển” rõ ràng hơn.

Kết quả mong đợi cần được suy ra từ yêu cầu hoặc quy tắc đã được xác nhận. Nếu yêu cầu chưa xác định hệ thống phải từ chối mã hay tự bỏ ưu đãi đang có khi hai ưu đãi xung đột, người thiết kế cần ghi nhận điểm chưa rõ để làm rõ với chủ sở hữu nghiệp vụ. Không tự chọn một hành vi rồi coi đó là tiêu chí đúng.

Phân biệt **kết quả mong đợi** với **kết quả thực tế**: kết quả mong đợi thuộc thiết kế ca; kết quả thực tế được ghi nhận khi thực thi. So sánh hai kết quả là cơ sở xác định ca đạt, không đạt hoặc bị chặn.

## 4. Test procedure — thủ tục kiểm thử

**Test procedure** là tập hợp chỉ dẫn theo thứ tự để chuẩn bị, thực hiện, quan sát và kết thúc việc kiểm thử. Nó trả lời câu hỏi *làm thế nào để chạy ca kiểm thử một cách lặp lại được?*

Một thủ tục có thể bao gồm:

- Môi trường, phiên bản và công cụ cần dùng.
- Cách chuẩn bị hoặc khôi phục dữ liệu ban đầu.
- Trình tự thao tác và điểm cần quan sát.
- Cách thu thập bằng chứng như ảnh chụp, log hoặc mã giao dịch.
- Cách dọn dữ liệu hoặc đưa môi trường về trạng thái sẵn sàng cho lần chạy tiếp theo.
- Danh sách ca kiểm thử sử dụng thủ tục đó.

Ví dụ, thủ tục **TP-CHECKOUT-APPLY-COUPON** có thể hướng dẫn người kiểm thử đăng nhập bằng tài khoản đã chuẩn bị, mở giỏ hàng, nạp dữ liệu của ca, nhập mã, xác nhận đơn hàng và ghi lại khoản giảm hiển thị. Mỗi ca truyền vào một bộ dữ liệu khác nhau, nhưng có thể dùng chung trình tự thao tác này.

Trong một số nhóm, các bước thực hiện được ghi ngay bên trong từng test case. Cách tổ chức đó vẫn có thể phù hợp. Dù lưu ở cùng một tài liệu hay tách riêng, cần giữ rõ hai ý: **test case xác định điều kiện, dữ liệu và kết quả cần chứng minh; test procedure chuẩn hóa cách thực hiện**. Một tập lệnh tự động có thể hiện thực hóa một phần hoặc toàn bộ thủ tục.

## 5. So sánh nhanh bốn khái niệm

| Khái niệm | Câu hỏi chính | Mức mô tả | Đầu ra điển hình |
|---|---|---|---|
| Test condition | Cần kiểm tra khía cạnh nào? | Phạm vi/điểm cần xác minh | Danh sách điều kiện có thể kiểm thử |
| Test scenario | Hoàn cảnh nghiệp vụ nào cần khảo sát? | Tình huống hoặc luồng khái quát | Các tình huống kiểm thử |
| Test case | Dữ liệu và kết quả cụ thể là gì? | Đặc tả có thể thực thi và đánh giá | Tiền điều kiện, đầu vào, kết quả mong đợi, liên kết truy vết |
| Test procedure | Thực hiện theo trình tự nào? | Hướng dẫn vận hành | Các bước chuẩn bị, thao tác, quan sát và kết thúc |

Hãy dùng phép thử ngắn sau để phân biệt: nếu câu mô tả bắt đầu bằng “xác minh rằng…” và nêu một khía cạnh, có thể đó là condition; nếu mô tả một hoàn cảnh sử dụng, có thể đó là scenario; nếu có dữ liệu cụ thể và kết quả mong đợi, đó là case; nếu chỉ dẫn thứ tự thao tác để thực thi, đó là procedure. Cần xét nội dung thực tế thay vì chỉ dựa vào tên tài liệu.

## 6. Ví dụ xuyên suốt: thiết kế kiểm thử cho mã giảm giá

Giả sử yêu cầu nghiệp vụ đã được xác nhận như sau:

> Thành viên đang hoạt động được dùng mã giảm giá còn hiệu lực cho đơn hàng có giá trị hàng hóa từ 500.000 đồng trở lên. Mức giảm bằng 10% giá trị hàng hóa, tối đa 100.000 đồng. Mã này không được kết hợp với ưu đãi khác. Phí vận chuyển không được tính vào giá trị hàng hóa để xét ngưỡng và tính mức giảm.

### 6.1. Tách yêu cầu thành test condition

| ID | Điều kiện kiểm thử | Căn cứ trong yêu cầu |
|---|---|---|
| **COND-01** | Tài khoản phải là thành viên đang hoạt động. | Điều kiện về thành viên |
| **COND-02** | Mã phải còn hiệu lực tại thời điểm áp dụng. | Điều kiện về mã |
| **COND-03** | Giá trị hàng hóa phải đạt tối thiểu 500.000 đồng. | Ngưỡng đơn hàng |
| **COND-04** | Khoản giảm bằng 10% và không vượt 100.000 đồng. | Công thức và mức trần |
| **COND-05** | Mã không được dùng cùng ưu đãi khác. | Quy tắc kết hợp |
| **COND-06** | Phí vận chuyển không tham gia phép tính ngưỡng và mức giảm. | Cơ sở tính toán |

### 6.2. Xây dựng test scenario

Từ các điều kiện trên, có thể tạo các kịch bản như:

- **SCN-01:** Thành viên đang hoạt động áp dụng mã còn hiệu lực cho đơn hàng có giá trị hàng hóa đúng ngưỡng.
- **SCN-02:** Thành viên áp dụng mã cho đơn hàng thấp hơn ngưỡng một đơn vị tiền tệ.
- **SCN-03:** Thành viên áp dụng mã cho đơn hàng có giá trị đủ lớn để khoản giảm chạm mức trần.
- **SCN-04:** Thành viên áp dụng mã khi đơn hàng đã có ưu đãi khác.
- **SCN-05:** Tài khoản không hoạt động hoặc mã đã hết hạn cố áp dụng mã.
- **SCN-06:** Giá trị hàng hóa chưa đạt ngưỡng nhưng tổng tiền sau khi cộng phí vận chuyển vượt ngưỡng.

Các kịch bản này giúp xác định những hoàn cảnh cần kiểm tra. Chúng chưa phải bộ ca hoàn chỉnh vì vẫn cần chốt trạng thái dữ liệu, giá trị cụ thể và kết quả mong đợi.

### 6.3. Chuyển kịch bản thành test case

| ID ca | Dữ liệu và tiền điều kiện chính | Kết quả mong đợi |
|---|---|---|
| **TC-01** | Thành viên hoạt động; mã còn hiệu lực; không có ưu đãi khác; giá trị hàng hóa 500.000 đồng. | Mã được chấp nhận; khoản giảm là 50.000 đồng. |
| **TC-02** | Như TC-01, nhưng giá trị hàng hóa là 499.999 đồng. | Mã không được áp dụng vì chưa đạt ngưỡng. |
| **TC-03** | Như TC-01, nhưng giá trị hàng hóa là 1.200.000 đồng. | Mức giảm tính theo tỷ lệ là 120.000 đồng nhưng khoản giảm thực tế bị giới hạn ở 100.000 đồng. |
| **TC-04** | Thành viên hoạt động; mã còn hiệu lực; đơn hàng đã có ưu đãi khác; giá trị hàng hóa 800.000 đồng. | Không có hai ưu đãi cùng được áp dụng. Cách từ chối hoặc xử lý ưu đãi hiện có phải theo quy tắc giao diện/nghiệp vụ đã được xác nhận. |
| **TC-05** | Thành viên hoạt động; mã còn hiệu lực; giá trị hàng hóa 480.000 đồng; phí vận chuyển 30.000 đồng. | Mã không được áp dụng vì giá trị hàng hóa vẫn dưới 500.000 đồng, dù tổng cộng phí vận chuyển là 510.000 đồng. |
| **TC-06** | Tài khoản không hoạt động; mã còn hiệu lực; giá trị hàng hóa 700.000 đồng. | Mã không được áp dụng do tài khoản không đủ điều kiện. |

Các giá trị ở TC-01 và TC-02 kiểm tra hai phía của ngưỡng; có thể bổ sung trường hợp 500.001 đồng để xác nhận phía trên ngưỡng. TC-03 kiểm tra mức trần. TC-05 kiểm tra hệ thống dùng đúng cơ sở tính là giá trị hàng hóa. Mỗi ca có thể liên kết tới nhiều condition, và mỗi condition có thể được kiểm tra bởi nhiều ca.

### 6.4. Viết test procedure để thực thi

Ví dụ thủ tục **TP-01 — Áp dụng mã tại màn hình thanh toán**:

1. Chọn môi trường kiểm thử và xác nhận phiên bản ứng dụng cần kiểm tra.
2. Chuẩn bị tài khoản, mã giảm giá, trạng thái hiệu lực và giỏ hàng theo tiền điều kiện của test case đang chạy.
3. Đăng nhập bằng tài khoản đã chuẩn bị và mở giỏ hàng.
4. Kiểm tra giá trị hàng hóa và phí vận chuyển trước khi áp dụng mã.
5. Nhập mã giảm giá và thực hiện thao tác áp dụng.
6. Ghi nhận trạng thái chấp nhận/từ chối, giá trị giảm, tổng tiền và thông báo hiển thị.
7. So sánh kết quả thực tế với kết quả mong đợi của test case; lưu bằng chứng và mã giao dịch nếu có.
8. Xóa hoặc khôi phục dữ liệu thử nghiệm theo quy định của môi trường.

Thủ tục tham chiếu dữ liệu từ từng ca. Khi chạy TC-01, bước chuẩn bị nạp giá trị hàng hóa 500.000 đồng; khi chạy TC-03, bước đó nạp 1.200.000 đồng. Nhờ vậy, thủ tục có thể tái sử dụng trong khi mục tiêu và tiêu chí đánh giá vẫn được quản lý ở từng ca.

## 7. Dùng kỹ thuật thiết kế test để tăng độ bao phủ

Sau khi xác định condition và scenario, người thiết kế chọn kỹ thuật phù hợp để tạo test case. Không cần tạo một ca cho mọi giá trị có thể có; cần chọn dữ liệu đại diện cho các lớp hành vi và rủi ro quan trọng.

### Phân lớp tương đương và giá trị biên

Với điều kiện ngưỡng 500.000 đồng, có thể chia giá trị hàng hóa thành lớp không đủ điều kiện (nhỏ hơn 500.000) và lớp đủ điều kiện (từ 500.000 trở lên). Chọn dữ liệu đại diện trong mỗi lớp, sau đó dùng phân tích giá trị biên để kiểm tra sát ngưỡng: 499.999, 500.000 và 500.001 đồng.

Phân lớp tương đương giúp giảm số lượng dữ liệu cần kiểm tra; giá trị biên tập trung vào những điểm dễ có lỗi do dùng sai toán tử lớn hơn thay vì lớn hơn hoặc bằng, làm tròn hoặc sai đơn vị.

### Bảng quyết định

Điều kiện áp dụng mã phụ thuộc vào nhiều yếu tố đồng thời: thành viên hoạt động, mã còn hiệu lực, đơn hàng đạt ngưỡng và không có ưu đãi khác. Bảng quyết định giúp liệt kê các tổ hợp điều kiện và hành động tương ứng. Cần bảo đảm mỗi quy tắc có ca đại diện, đặc biệt với các tổ hợp có thể bị bỏ sót khi chỉ kiểm tra từng điều kiện riêng lẻ.

### Kiểm thử chuyển trạng thái

Nếu mã giảm giá có vòng đời như “chưa kích hoạt → còn hiệu lực → đã sử dụng” hoặc “còn hiệu lực → hết hạn”, hãy kiểm tra hành vi tại các trạng thái và chuyển tiếp liên quan. Ví dụ, mã còn hiệu lực có thể được áp dụng; sau khi đơn hàng hoàn tất, mã chuyển sang đã sử dụng và không được dùng lại nếu quy tắc quy định dùng một lần. Ca kiểm thử cần nêu trạng thái ban đầu, sự kiện kích hoạt và trạng thái mong đợi.

### Kiểm thử theo rủi ro

Ưu tiên thiết kế và thực thi dựa trên khả năng xảy ra lỗi cùng mức ảnh hưởng. Với mã giảm giá, sai mức trần có thể gây thất thoát doanh thu; áp dụng đồng thời hai ưu đãi có thể gây sai giá; lỗi thông báo có thể ít nghiêm trọng hơn lỗi tính tiền. Việc ưu tiên cần dựa trên đánh giá rủi ro đã thống nhất, không chỉ dựa vào độ dễ viết hoặc số lượng ca.

## 8. Truy vết từ yêu cầu đến kết quả thực thi

Truy vết giúp trả lời hai chiều: mỗi yêu cầu đã có điều kiện và ca kiểm thử nào; mỗi ca đang kiểm tra yêu cầu hoặc rủi ro nào. Có thể duy trì chuỗi liên kết như sau:

**Requirement → Test condition → Test scenario → Test case → Test procedure → Execution result / Defect**

Ví dụ, yêu cầu về ngưỡng 500.000 đồng liên kết tới COND-03, các kịch bản SCN-01 và SCN-02, rồi tới TC-01 và TC-02. Hai ca này có thể được thực hiện bằng TP-01. Khi thực thi, nhóm ghi kết quả thực tế, trạng thái đạt/không đạt/bị chặn và bằng chứng. Nếu phát hiện lỗi, liên kết lỗi về ca, điều kiện và yêu cầu nguồn để phân tích tác động.

Ma trận truy vết tối thiểu có thể dùng các cột: mã yêu cầu, mã condition, mã scenario, mã test case, mã procedure và trạng thái thực thi. Khi yêu cầu thay đổi, nhóm có thể xác định những ca cần cập nhật hoặc chạy hồi quy. Khi một condition chưa có ca liên kết, đó là dấu hiệu có thể còn khoảng trống bao phủ.

Không nên xem số lượng ca là thước đo duy nhất của độ bao phủ. Một yêu cầu có nhiều ca trùng lặp vẫn có thể bỏ sót một tổ hợp quan trọng. Hãy đánh giá xem các điều kiện, lớp tương đương, giá trị biên, tổ hợp quyết định, chuyển trạng thái và rủi ro liên quan đã được bao phủ hợp lý hay chưa.

## 9. Lỗi thường gặp khi thiết kế

- **Gọi mọi thứ là test case:** danh sách tình huống cấp cao bị coi là ca hoàn chỉnh dù thiếu dữ liệu và kết quả mong đợi. Hãy bổ sung các thông tin cần thiết để có thể đánh giá đạt/không đạt.
- **Viết scenario thành các bước thao tác:** mô tả bị khóa vào một giao diện hoặc cách thực hiện. Hãy giữ scenario ở mức hoàn cảnh nghiệp vụ và đưa thứ tự thao tác vào procedure.
- **Không có kết quả mong đợi đo được:** các cụm như “hiển thị chính xác” không xác định được điều gì là chính xác. Hãy ghi giá trị, trạng thái hoặc thông báo cụ thể dựa trên yêu cầu.
- **Dùng dữ liệu không đại diện:** chỉ kiểm tra một giá trị ở giữa miền hợp lệ và bỏ qua biên, lớp không hợp lệ hoặc tổ hợp điều kiện. Hãy chọn kỹ thuật thiết kế phù hợp với quy tắc.
- **Procedure chứa dữ liệu cố định cho mọi ca:** thủ tục không thể tái sử dụng và dễ chạy sai ca. Hãy lấy dữ liệu từ test case hoặc bộ dữ liệu được ca tham chiếu.
- **Thiếu liên kết truy vết:** ca không cho biết nó chứng minh yêu cầu nào. Hãy gắn ID yêu cầu và condition từ lúc thiết kế.
- **Tự suy diễn hành vi còn thiếu trong yêu cầu:** kết quả mong đợi có thể không được nghiệp vụ chấp nhận. Hãy ghi nhận câu hỏi và làm rõ trước khi chốt tiêu chí.

## 10. Tự kiểm tra chất lượng đầu ra

Trước khi bàn giao bộ thiết kế, hãy kiểm tra:

- Mỗi test condition có nguồn từ yêu cầu, quy tắc hoặc rủi ro cụ thể.
- Mỗi test scenario mô tả được hoàn cảnh nghiệp vụ và condition cần kiểm tra.
- Mỗi test case có tiền điều kiện, dữ liệu đầu vào, kết quả mong đợi rõ ràng và ID truy vết.
- Kết quả mong đợi có thể quan sát hoặc đo lường, không dựa vào suy đoán.
- Test procedure đủ rõ để người khác thực hiện lại và thu thập bằng chứng.
- Các lớp tương đương, giá trị biên, tổ hợp quyết định và chuyển trạng thái được cân nhắc khi phù hợp.
- Các ca rủi ro cao được ưu tiên và mọi khoảng trống hoặc điểm chưa rõ được ghi nhận.
- Có thể lần theo liên kết từ yêu cầu đến ca và từ ca đến kết quả thực thi.

Khi bốn khái niệm được phân biệt rõ, nhóm có thể chuyển yêu cầu thành bộ kiểm thử có cấu trúc: phạm vi cần xác minh được xác định, tình huống nghiệp vụ được bao phủ, dữ liệu và kết quả được cụ thể hóa, cách thực thi được chuẩn hóa, và bằng chứng có thể truy ngược về yêu cầu ban đầu.
