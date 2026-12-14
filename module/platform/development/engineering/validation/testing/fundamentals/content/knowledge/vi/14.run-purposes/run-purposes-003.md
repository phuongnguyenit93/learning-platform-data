# Kiểm thử smoke và kiểm tra nhanh khả năng dùng được của bản build

> **Chương: Mục đích các lượt chạy** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Sau khi build hoặc triển khai một phiên bản mới, nhóm cần biết liệu bản build có đủ ổn định để tiếp tục kiểm thử hay không. **Smoke testing** thực hiện một tập kiểm tra ngắn trên các chức năng và đường đi quan trọng để phát hiện lỗi nghiêm trọng khiến việc kiểm thử sâu không thể tiếp tục. **Kiểm tra nhanh khả năng dùng được của bản build** bổ sung góc nhìn thực tế: ứng dụng có khởi động, đăng nhập, điều hướng và hoàn thành được một nhiệm vụ cốt lõi hay không. Đây là cổng kiểm tra ban đầu, không phải kết luận rằng toàn bộ sản phẩm đã đạt chất lượng hoặc sẵn sàng phát hành.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích smoke testing và mục đích của lượt kiểm tra nhanh sau build/deploy.
2. Phân biệt smoke testing với sanity testing, regression testing, build verification testing và acceptance testing.
3. Chọn các chức năng, luồng và điều kiện tối thiểu có giá trị để đưa vào smoke suite.
4. Chuẩn bị build, môi trường, dữ liệu và phụ thuộc trước khi chạy kiểm tra.
5. Thiết kế smoke test thủ công hoặc tự động, có expected result và hậu điều kiện rõ.
6. Đưa ra quyết định tiếp tục kiểm thử, từ chối build hoặc tạm dừng do môi trường chưa sẵn sàng.
7. Ghi nhận bằng chứng, defect và giới hạn của lượt chạy để người khác có thể tái hiện và ra quyết định.

## 2. Smoke testing là gì?

**Smoke testing** là hoạt động kiểm tra nhanh một bản build hoặc một phiên bản đã triển khai bằng một tập trường hợp có chọn lọc, tập trung vào những chức năng cốt lõi và rủi ro lớn. Mục đích là trả lời câu hỏi:

> **Bản build này có đủ hoạt động để nhóm tiếp tục kiểm thử sâu hơn không?**

Smoke test thường có các đặc điểm:

- **Phạm vi rộng ở mức luồng chính nhưng độ sâu hạn chế:** kiểm tra các chức năng thiết yếu thay vì mọi trường hợp biên.
- **Thời gian thực thi ngắn:** giúp phát hiện sớm build hỏng hoặc cấu hình sai.
- **Tập trung vào lỗi chặn:** ứng dụng không khởi động, không đăng nhập được, không truy cập được chức năng chính, dữ liệu cốt lõi không lưu.
- **Có thể lặp lại:** thường chạy sau mỗi build đáng kể, triển khai lên môi trường test hoặc thay đổi cấu hình quan trọng.
- **Kết quả hỗ trợ quyết định:** tiếp tục kiểm thử, trả build để sửa hoặc điều tra môi trường.

Tên gọi và mức độ chi tiết có thể khác nhau giữa các tổ chức. Một số nhóm dùng thuật ngữ *build verification test (BVT)* cho tập kiểm tra xác minh build đủ điều kiện đi tiếp. Nhóm cần thống nhất định nghĩa và cổng chất lượng nội bộ, tránh tranh luận chỉ dựa vào tên.

### 2.1. Smoke test không phải kiểm thử toàn diện

Một ứng dụng thương mại điện tử có thể có hàng trăm màn hình, nhiều phương thức thanh toán, thiết bị, vai trò và trạng thái đơn. Smoke test có thể chỉ kiểm tra:

1. Ứng dụng khởi động và trang chính tải được.
2. Người dùng thử đăng nhập bằng tài khoản hợp lệ.
3. Có thể tìm và mở trang sản phẩm.
4. Có thể thêm sản phẩm vào giỏ.
5. Có thể đi tới bước xác nhận đơn bằng cổng thanh toán sandbox.
6. Đơn thử được tạo và hiển thị trạng thái dự kiến.

Tập này không chứng minh tất cả phương thức thanh toán, mã giảm giá, phân quyền, hiệu năng tải lớn, bảo mật hoặc mọi giá trị biên đều đúng. Nó chỉ giúp phát hiện sớm một số lỗi nghiêm trọng trước khi đầu tư thời gian vào các test sâu hơn.

## 3. Phân biệt smoke, sanity, regression và acceptance testing

Các thuật ngữ này đôi khi được dùng khác nhau giữa nhóm và tổ chức. Bảng dưới mô tả cách phân biệt thực dụng; dự án nên ghi rõ định nghĩa đang áp dụng.

| Hoạt động | Mục đích chính | Phạm vi thường gặp | Thời điểm điển hình |
| --- | --- | --- | --- |
| **Smoke testing** | Xác định build có đủ hoạt động để kiểm thử tiếp không | Một số chức năng/luồng cốt lõi, lỗi chặn | Sau build hoặc deploy mới |
| **Build verification testing (BVT)** | Xác minh artifact/build đáp ứng điều kiện cơ bản của pipeline | Kiểm tra khởi động, health, cấu hình, test cốt lõi | Trong CI/CD hoặc sau triển khai |
| **Sanity testing** | Kiểm tra nhanh một khu vực cụ thể sau thay đổi nhỏ hoặc sửa lỗi | Hẹp hơn, tập trung vào chức năng vừa thay đổi và vùng liên quan | Sau bản sửa hoặc thay đổi có phạm vi rõ |
| **Regression testing** | Phát hiện tác động ngoài ý muốn do thay đổi | Các test liên quan đến khu vực bị ảnh hưởng, có thể rộng | Sau sửa lỗi, refactor, thêm tính năng |
| **Acceptance testing** | Xác nhận giải pháp đáp ứng nhu cầu và tiêu chí chấp nhận | Nhiệm vụ/nghiệp vụ và điều kiện bàn giao | Trước nghiệm thu, pilot hoặc phát hành |
| **Exploratory testing** | Khám phá hành vi, rủi ro và tình huống chưa được mô tả trước | Linh hoạt theo quan sát và giả thuyết | Trong quá trình tìm hiểu tính năng hoặc rủi ro |

### 3.1. Ví dụ phân biệt

Sau khi nhóm triển khai bản build mới:

- Chạy kiểm tra đăng nhập, tìm sản phẩm và tạo đơn thử để quyết định có thể bắt đầu test sâu: **smoke testing**.
- Sau khi sửa lỗi áp mã giảm giá, kiểm tra nhanh các trường hợp liên quan trực tiếp đến mã: **sanity testing** theo cách gọi của nhóm.
- Chạy lại bộ test về giỏ hàng, tổng tiền, thanh toán và hoàn tiền có thể bị ảnh hưởng: **regression testing**.
- Để nhân viên bán hàng thực hiện quy trình tạo đơn và xử lý ngoại lệ theo tiêu chí đã duyệt: **acceptance/UAT**.

Smoke test có thể là một phần của regression suite hoặc pipeline BVT, nhưng mục tiêu và phạm vi vẫn cần được phân biệt. Smoke test đạt không đồng nghĩa regression đã đạt; regression đạt cũng không tự chứng minh người dùng chấp nhận quy trình.

## 4. Mục tiêu và giới hạn của lượt kiểm tra nhanh

### 4.1. Những gì smoke testing cần phát hiện

- Build không cài đặt, không khởi động hoặc crash ngay khi mở.
- Dịch vụ chính không healthy hoặc endpoint cốt lõi không phản hồi.
- Lỗi cấu hình khiến ứng dụng không kết nối được cơ sở dữ liệu hoặc dependency bắt buộc.
- Người dùng không thể đăng nhập hoặc bị chuyển hướng sai.
- Một luồng nghiệp vụ cốt lõi không thể hoàn tất ở mức cơ bản.
- Dữ liệu quan trọng không được lưu hoặc trạng thái hiển thị sai nghiêm trọng.
- Thông báo lỗi hoặc quyền truy cập làm chặn người dùng thực hiện nhiệm vụ chính.

### 4.2. Những gì không nên kỳ vọng từ smoke testing

- Bao phủ mọi yêu cầu, mọi nhánh code hoặc mọi tổ hợp dữ liệu.
- Thay thế kiểm thử chi tiết về chức năng, bảo mật, hiệu năng và khả năng tiếp cận.
- Chứng minh không còn defect.
- Xác nhận mọi hệ thống đối tác hoạt động giống production nếu chỉ dùng sandbox/mock.
- Thay thế UAT hoặc quyết định phát hành của người có thẩm quyền.
- Tự động xác nhận môi trường test không có lỗi chỉ vì một endpoint trả HTTP 200.

Một smoke suite tốt có thể giúp nhóm tránh kiểm thử sâu trên build hỏng. Nhưng nếu suite quá nhỏ hoặc chỉ kiểm tra trang chủ, nó có thể cho kết quả xanh dù chức năng cốt lõi đã hỏng. Cần lựa chọn dựa trên rủi ro và mục tiêu của bản build.

## 5. Khi nào nên chạy smoke test?

Smoke testing thường được thực hiện sau những thay đổi có thể ảnh hưởng tới khả năng hoạt động cơ bản:

| Sự kiện | Vì sao cần kiểm tra nhanh? |
| --- | --- |
| Có build mới từ CI | Xác minh artifact có thể chạy và các đường đi thiết yếu không bị hỏng |
| Deploy lên QA/staging | Xác minh cấu hình, biến môi trường, secret và dependency đúng |
| Cập nhật cấu hình hoặc feature flag | Phát hiện thay đổi làm tắt nhầm tính năng hoặc gây lỗi khởi động |
| Nâng phiên bản thư viện/runtime | Kiểm tra nhanh khả năng tương thích và hoạt động cốt lõi |
| Sửa lỗi nghiêm trọng/hotfix | Xác nhận bản sửa không làm hỏng luồng thiết yếu |
| Thay đổi schema hoặc migration | Xác minh ứng dụng khởi động, đọc/ghi dữ liệu cơ bản |
| Khôi phục môi trường sau sự cố | Xác nhận dịch vụ và dữ liệu cần thiết đã hoạt động |

Không nhất thiết chạy toàn bộ smoke suite sau mọi thay đổi tài liệu hoặc thay đổi không ảnh hưởng artifact. Nhóm có thể chọn một tập rút gọn theo phạm vi thay đổi, nhưng cần có quy tắc và lý do rõ.

## 6. Thiết kế một smoke suite có giá trị

Smoke suite cần nhỏ nhưng có khả năng phát hiện những lỗi khiến việc kiểm thử sâu trở nên lãng phí. Có thể thiết kế theo sáu bước.

### Bước 1 — Xác định mục tiêu của build

Hỏi:

- Build này được tạo để kiểm tra thay đổi nào?
- Nhóm cần xác nhận những chức năng nào vẫn hoạt động?
- Có thay đổi hạ tầng, dependency, schema hoặc cấu hình không?
- Rủi ro nghiêm trọng nào có thể chặn kiểm thử?

### Bước 2 — Chọn đường đi quan trọng

Ưu tiên:

- Khởi động ứng dụng và health check.
- Xác thực và phân quyền cơ bản.
- Điều hướng tới chức năng chính.
- Thực hiện một hành động tạo ra kết quả có thể quan sát.
- Đọc lại trạng thái đã lưu.
- Xử lý một trường hợp lỗi cơ bản nếu đó là đường đi thiết yếu.

Không chọn test chỉ vì dễ tự động hóa. Một chức năng ít được dùng nhưng khi hỏng sẽ khiến toàn bộ nghiệp vụ ngừng hoạt động có thể cần nằm trong smoke suite.

### Bước 3 — Đặt điều kiện pass rõ ràng

Mỗi smoke test nên có:

- Build và môi trường cụ thể.
- Tiền điều kiện và dữ liệu có thể tái tạo.
- Hành động chính.
- Expected result quan sát được.
- Thời gian chờ hợp lý hoặc timeout được thống nhất.
- Hậu điều kiện, ví dụ đơn thử được lưu với trạng thái mong đợi.

“Trang không báo lỗi” hoặc “API trả 200” thường chưa đủ. Cần xác minh kết quả nghiệp vụ tối thiểu và dữ liệu quan trọng nếu có.

### Bước 4 — Giữ thời gian thực thi ngắn

Smoke test thường ưu tiên:

- Ít dữ liệu và tài khoản chuẩn bị sẵn.
- API hoặc service-level checks cho phần lớn xác minh ổn định.
- Một số UI checks cho luồng quan trọng mà API không thể đại diện đầy đủ.
- Tránh chờ xử lý kéo dài, phụ thuộc bên ngoài không cần thiết hoặc dữ liệu phức tạp.
- Dọn dữ liệu sau test để có thể chạy lại.

Không có ngưỡng thời gian chung cho mọi hệ thống. Nhóm nên thống nhất mục tiêu runtime theo tốc độ pipeline và độ phức tạp môi trường.

### Bước 5 — Kiểm soát phụ thuộc

Ghi rõ dịch vụ nào là thật, dịch vụ nào dùng sandbox, mock hoặc simulator. Nếu payment gateway dùng sandbox, kết quả chỉ chứng minh luồng sandbox theo cấu hình đã thử. Không được báo đã xác minh thanh toán production.

### Bước 6 — Xác định quyết định sau lượt chạy

- **Pass:** build đủ điều kiện để tiếp tục các test sâu hơn trong phạm vi đã xác định.
- **Fail:** có lỗi sản phẩm/build chặn; tạo defect hoặc trả build về xử lý.
- **Blocked:** không thể kết luận vì môi trường, dữ liệu, quyền hoặc dependency không sẵn sàng.
- **Not run:** test chưa được thực thi; không tính là pass.

## 7. Ví dụ smoke suite cho ứng dụng thương mại điện tử

Giả sử build mới thay đổi trang giỏ hàng và cách tính tổng tiền. Nhóm muốn xác nhận ứng dụng đủ hoạt động để tester bắt đầu kiểm thử chi tiết.

### 7.1. Phạm vi smoke test

**In scope**

- Ứng dụng và API chính khởi động.
- Người dùng thử đăng nhập.
- Danh sách sản phẩm và trang chi tiết tải được.
- Có thể thêm một sản phẩm vào giỏ.
- Tổng tiền cơ bản được hiển thị.
- Có thể tạo đơn thử qua payment sandbox và đọc lại trạng thái.

**Out of scope**

- Tất cả mã giảm giá và quy tắc khuyến mãi.
- Kiểm thử tải cao và kiểm thử bảo mật chuyên sâu.
- Đối soát với ngân hàng hoặc cổng thanh toán production.
- Mọi thiết bị/trình duyệt và các luồng hoàn tiền.

### 7.2. Các test case smoke mẫu

| Test ID | Tiền điều kiện | Thao tác | Expected result | Rủi ro được kiểm tra |
| --- | --- | --- | --- | --- |
| SMK-01 | Build đã deploy, health endpoint được cấu hình | Gọi health check | Ứng dụng báo trạng thái sẵn sàng theo contract | Dịch vụ không khởi động hoặc dependency bắt buộc lỗi |
| SMK-02 | Tài khoản test hợp lệ | Đăng nhập | Phiên hợp lệ được tạo, người dùng vào trang chính | Xác thực hoặc session bị hỏng |
| SMK-03 | Có sản phẩm test đang hoạt động | Mở danh sách và chi tiết sản phẩm | Dữ liệu cơ bản tải được, không có lỗi chặn | API/catalog hoặc điều hướng hỏng |
| SMK-04 | Người dùng đã đăng nhập | Thêm một sản phẩm vào giỏ | Giỏ hiển thị đúng sản phẩm và số lượng | Chức năng giỏ hàng không hoạt động |
| SMK-05 | Giỏ có một sản phẩm | Mở bước xác nhận | Tổng tiền và thông tin đơn cơ bản được hiển thị | Lỗi tính tổng hoặc dữ liệu không truyền |
| SMK-06 | Payment sandbox sẵn sàng | Tạo đơn thử và hoàn tất luồng sandbox | Đơn được tạo, trạng thái phản ánh kết quả sandbox | Luồng cốt lõi bị chặn |
| SMK-07 | Có mã đơn từ SMK-06 | Tra cứu lại đơn | Đơn tồn tại và dữ liệu cốt lõi nhất quán | API báo thành công nhưng dữ liệu không lưu |

Đây là bộ test minh họa. Một dự án thực tế cần thay endpoint, vai trò, trạng thái, dữ liệu và tiêu chí bằng hợp đồng đã được phê duyệt. Nếu không được phép tạo đơn hoặc giao dịch trong môi trường smoke, hãy dùng sandbox và cơ chế dữ liệu thử an toàn.

### 7.3. Vì sao không chỉ kiểm tra trang chủ?

Trang chủ có thể tải được trong khi:

- Đăng nhập trả lỗi do session store không hoạt động.
- API sản phẩm không truy cập được.
- Giỏ hàng không lưu dữ liệu.
- Checkout không tạo đơn.
- Database chỉ đọc được nhưng không ghi được.

Smoke suite nên đi qua **một lát cắt nghiệp vụ đủ đại diện** để phát hiện các lỗi chặn quan trọng. Không cần thử mọi trường hợp; cần kiểm tra một vài điểm nối thiết yếu.

## 8. Kiểm tra nhanh khả năng dùng được của bản build

Smoke test thường nhấn mạnh khả năng hoạt động kỹ thuật và các đường đi cốt lõi. Kiểm tra nhanh khả năng dùng được bổ sung góc nhìn về việc **người dùng có thể bắt đầu và hoàn thành một nhiệm vụ cơ bản hay không**.

Đây không phải usability study đầy đủ. Một lượt kiểm tra ngắn có thể dùng để phát hiện lỗi chặn rõ ràng trước khi tổ chức đánh giá trải nghiệm sâu hơn.

### 8.1. Các câu hỏi nên quan sát

- Người dùng có mở được ứng dụng và nhận biết đang ở màn hình nào không?
- Có tìm thấy chức năng chính từ điều hướng không?
- Nhãn, nút và thông báo có đủ rõ để biết hành động tiếp theo?
- Một nhiệm vụ cốt lõi có thể hoàn thành mà không bị lỗi chặn?
- Khi nhập dữ liệu không hợp lệ, thông báo có chỉ ra vấn đề và cách xử lý?
- Sau khi thao tác, người dùng có nhận biết trạng thái đã lưu/thành công hay chưa?
- Nội dung có bị cắt, che khuất hoặc không thể thao tác trên cấu hình thiết bị mục tiêu?

### 8.2. Ví dụ quick usability check

Giao nhiệm vụ:

> “Hãy tìm một sản phẩm có sẵn, thêm một sản phẩm vào giỏ và cho biết tổng tiền trước khi xác nhận đơn.”

Quan sát nhanh:

| Điểm quan sát | Dấu hiệu đạt ở mức kiểm tra nhanh | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Tìm chức năng | Người dùng nhận ra cách tìm sản phẩm | Không thấy ô tìm kiếm hoặc danh mục |
| Nhận biết trạng thái | Giỏ hàng hiển thị số lượng đã thêm | Không biết sản phẩm đã được thêm hay chưa |
| Hiểu tổng tiền | Nhãn tổng tiền và đơn vị rõ | Không phân biệt tổng hàng, phí và giảm giá |
| Tiếp tục thao tác | Có thể tới bước kế tiếp khi dữ liệu hợp lệ | Nút bị che hoặc thao tác không phản hồi |
| Xử lý lỗi | Thông báo nêu vấn đề và hướng xử lý | Chỉ hiện “Có lỗi xảy ra” mà không có hướng tiếp theo |

Nếu người dùng hoàn thành nhiệm vụ, điều đó chỉ là tín hiệu ban đầu trong bối cảnh và số người tham gia đã thử. Không thể suy rộng thành kết luận rằng sản phẩm dễ sử dụng với mọi nhóm người dùng. Các vấn đề khả năng tiếp cận, trải nghiệm và mức độ hài lòng cần hoạt động đánh giá phù hợp hơn.

### 8.3. Kết hợp kiểm tra kỹ thuật và kiểm tra nhiệm vụ

Một build có thể vượt qua health check nhưng người dùng không tìm được nút bắt đầu. Ngược lại, giao diện có thể trông hoạt động nhưng thao tác không được lưu. Vì vậy:

- Kiểm tra kỹ thuật xác minh ứng dụng, API và dữ liệu cốt lõi hoạt động.
- Kiểm tra nhiệm vụ xác minh người dùng có thể thực hiện một thao tác đại diện và hiểu kết quả.
- Khi một trong hai không đạt, ghi nhận rõ đó là lỗi kỹ thuật, vấn đề nội dung/UX hay thiếu căn cứ yêu cầu.

## 9. Chuẩn bị trước khi chạy

Smoke test nhanh nhưng vẫn cần chuẩn bị để tránh kết luận sai do môi trường hoặc dữ liệu.

### 9.1. Xác minh build

Ghi lại:

- Build number, commit hoặc artifact ID.
- Phiên bản ứng dụng/API và thời điểm build.
- Môi trường đã triển khai.
- Feature flags và cấu hình quan trọng.
- Migration/schema version nếu có.

Không nên kiểm tra một build rồi báo cáo cho build khác. Nếu deploy lại trong khi smoke đang chạy, cần xác định test run nào gắn với artifact nào.

### 9.2. Xác minh môi trường và dependency

Kiểm tra:

- Ứng dụng đã khởi động và health check đạt theo contract.
- Database, cache, queue và dịch vụ bắt buộc sẵn sàng.
- Endpoint, DNS, chứng thư, quyền và secret đúng.
- Sandbox hoặc simulator có thể truy cập.
- Log, trace và monitoring đủ để điều tra nếu test fail.

Nếu một dependency ngoài đang bảo trì, cần ghi trạng thái blocked hoặc điều chỉnh scope có phê duyệt. Không được bỏ qua dependency rồi báo smoke toàn luồng pass.

### 9.3. Chuẩn bị dữ liệu và tài khoản

- Tài khoản test có vai trò và quyền phù hợp.
- Sản phẩm, đơn hàng hoặc dữ liệu mẫu ở trạng thái đã biết.
- Dữ liệu không xung đột với test run khác.
- Có cách reset hoặc cleanup.
- Không sử dụng dữ liệu khách hàng thật hoặc bí mật không cần thiết.
- Ghi rõ các mã định danh để truy xuất log và bản ghi sau chạy.

## 10. Quy trình chạy smoke test và quyết định build

```mermaid
flowchart TD
    A["Nhận build / deploy mới"] --> B["Ghi build ID, môi trường, cấu hình"]
    B --> C["Kiểm tra môi trường và dependency"]
    C --> D{"Môi trường sẵn sàng?"}
    D -->|"Không"| X["Blocked: báo owner môi trường"]
    D -->|"Có"| E["Chạy smoke suite đã chọn"]
    E --> F["Ghi actual, log, thời điểm và evidence"]
    F --> G{"Có test fail?"}
    G -->|"Có"| H["Triage: lỗi build, ứng dụng, dữ liệu hay môi trường"]
    H --> I["Tạo defect hoặc issue môi trường"]
    I --> J["Trả build / sửa / deploy lại"]
    J --> B
    G -->|"Không"| K["Xác nhận smoke pass trong scope"]
    K --> L["Bắt đầu kiểm thử sâu hơn"]
```

### Bước 1 — Nhận và định danh build

Đảm bảo nhóm biết chính xác artifact cần kiểm tra. Nếu thiếu build ID hoặc không rõ môi trường, dừng để xác minh trước khi tạo báo cáo.

### Bước 2 — Kiểm tra môi trường

Xác minh dịch vụ, tài khoản, dữ liệu và dependency. Nếu môi trường không sẵn sàng, ghi **blocked**; không kết luận sản phẩm fail chỉ vì máy chủ test đang tắt.

### Bước 3 — Chạy các test có mức ưu tiên cao

Chạy theo thứ tự từ kiểm tra khởi động/health tới luồng nghiệp vụ cốt lõi. Nếu test đầu tiên phát hiện lỗi chặn, nhóm có thể dừng các test phụ thuộc để tiết kiệm thời gian.

### Bước 4 — Ghi bằng chứng

Mỗi test run cần ghi:

- Test ID và mục tiêu.
- Build, môi trường, cấu hình.
- Dữ liệu/tiền điều kiện.
- Thời điểm và bước thực hiện.
- Expected result và actual result.
- Pass/fail/blocked/not run.
- Log, trace ID, ảnh hoặc bản ghi cần thiết.

### Bước 5 — Phân loại kết quả và triage

Xác định failure thuộc ứng dụng, build, cấu hình, dữ liệu, dependency hay test script. Khi cần, phối hợp developer và vận hành để điều tra. Không tự động gắn mọi failure cho ứng dụng; cũng không bỏ qua failure khó tái hiện.

### Bước 6 — Quyết định tiếp tục hay trả build

Smoke pass cho phép bắt đầu test sâu hơn trong scope đã định. Smoke fail ở chức năng chặn thường khiến build bị từ chối hoặc tạm dừng. Nếu blocked do môi trường, cần owner và thời hạn xử lý.

## 11. Tiêu chí bắt đầu và kết thúc

### 11.1. Entry criteria — điều kiện bắt đầu

- Có build/artifact được định danh.
- Build đã triển khai đúng môi trường.
- Môi trường và dependency cần thiết sẵn sàng.
- Tài khoản, quyền và dữ liệu test đã chuẩn bị.
- Smoke suite có phiên bản và expected result rõ.
- Có cách thu thập log/bằng chứng và người liên hệ khi phát sinh lỗi.

### 11.2. Exit criteria — điều kiện kết thúc

- Các test smoke bắt buộc đã chạy hoặc có lý do chưa chạy.
- Không còn failure chặn trong phạm vi smoke đã xác định, hoặc có quyết định xử lý theo quy trình.
- Defect/issue môi trường được ghi nhận và có owner.
- Build, môi trường, kết quả và bằng chứng được lưu.
- Các giới hạn và phần chưa kiểm tra được nêu rõ.
- Có quyết định tiếp tục kiểm thử sâu hơn hoặc trả build.

**Không nên đặt exit criteria đơn giản là “mọi test đều xanh”** nếu có test chưa chạy, bị bỏ qua hoặc scope quá hẹp. Cần nêu mẫu số: bao nhiêu test bắt buộc, bao nhiêu pass, fail, blocked và not run.

## 12. Tự động hóa smoke suite

Smoke test thường là ứng viên tốt cho tự động hóa vì cần chạy nhanh và lặp lại sau nhiều build. Tuy nhiên, tự động hóa chỉ có giá trị khi test ổn định, có oracle rõ và không tạo tác động ngoài ý muốn.

### 12.1. Chọn test phù hợp

Ưu tiên tự động hóa:

- Health/readiness checks.
- API xác thực và truy xuất dữ liệu cơ bản.
- Một luồng tạo dữ liệu thử có cleanup.
- Kiểm tra trạng thái lưu sau thao tác.
- Kiểm tra contract cốt lõi giữa các dịch vụ.

Có thể giữ một số kiểm tra UI thủ công hoặc tự động chọn lọc để xác nhận ứng dụng thực sự dùng được. Không nên đưa quá nhiều thao tác UI mong manh vào smoke suite nếu API checks đã cung cấp bằng chứng ổn định cho logic phía sau.

### 12.2. Ví dụ pipeline ở mức khái niệm

```yaml
stages:
  - build
  - deploy_test
  - smoke
  - deeper_tests

smoke:
  stage: smoke
  script:
    - check_health_endpoint
    - verify_test_login
    - verify_catalog_read
    - verify_create_test_order
  rules:
    - if: build_deployed_to_test
```

Đây là pseudoconfiguration minh họa, không phải cấu hình hợp lệ cho một CI provider cụ thể. Trong pipeline thực tế, thay các lệnh bằng script, job và điều kiện đúng với công cụ đang dùng; bảo đảm dữ liệu thử an toàn và cleanup kể cả khi job thất bại.

### 12.3. Ví dụ kiểm tra API bằng Python

```python
import requests


def check_health(base_url: str) -> None:
    response = requests.get(
        f"{base_url}/health/ready",
        timeout=5,
    )
    response.raise_for_status()

    payload = response.json()
    assert payload.get("status") == "ready"
```

Ví dụ chỉ minh họa cách kiểm tra readiness endpoint. Đường dẫn /health/ready và trường status phải khớp contract thật. Health endpoint cần được thiết kế để phản ánh những dependency bắt buộc phù hợp; nếu chỉ kiểm tra tiến trình còn sống, nó có thể báo healthy trong khi ứng dụng không thể xử lý yêu cầu nghiệp vụ.

### 12.4. Tránh smoke test flaky

Một smoke test không ổn định có thể khiến nhóm mất niềm tin vào pipeline. Hãy:

- Dùng dữ liệu có thể tạo và dọn một cách xác định.
- Tránh phụ thuộc thứ tự hoặc dữ liệu dùng chung giữa nhiều job.
- Dùng timeout theo đặc tính hệ thống, không chờ tùy tiện.
- Phân biệt lỗi ứng dụng với dependency/environment.
- Không retry vô hạn để biến failure thành pass.
- Lưu log và trace để điều tra.
- Theo dõi tỷ lệ flaky và sửa nguyên nhân gốc.

Nếu phải retry, ghi rõ số lần và lý do. Kết quả pass sau retry không nên che mất lần fail đầu nếu failure có ý nghĩa với độ tin cậy.

## 13. Ghi nhận defect từ smoke test

Defect được phát hiện ở smoke test thường có mức ưu tiên cao vì có thể chặn nhiều hoạt động tiếp theo. Báo cáo cần ngắn nhưng đủ tái hiện:

| Trường | Ví dụ |
| --- | --- |
| Defect ID | SMK-DEF-014 |
| Build | web-2026.12.14-rc2 |
| Môi trường | QA |
| Test ID | SMK-06 |
| Tiền điều kiện | Tài khoản test hợp lệ, payment sandbox sẵn sàng |
| Bước | Thêm sản phẩm, mở checkout, gửi yêu cầu tạo đơn |
| Expected | Đơn thử được tạo với trạng thái chờ thanh toán |
| Actual | API trả lỗi 500 và không tạo đơn |
| Bằng chứng | Request ID, response đã loại bỏ bí mật, log/trace và thời điểm |
| Tác động | Luồng đặt hàng cốt lõi không thể kiểm thử tiếp |
| Phân loại ban đầu | Có thể là lỗi ứng dụng hoặc dependency; cần điều tra |

Không ghi token, mật khẩu, thông tin thẻ hoặc dữ liệu cá nhân không cần thiết vào defect. Nếu actual do payment sandbox gián đoạn, ghi issue môi trường/dependency và trạng thái blocked thay vì kết luận chắc chắn lỗi code.

### 13.1. Phân biệt fail và blocked

| Kết quả | Khi nào dùng? | Ví dụ |
| --- | --- | --- |
| **Pass** | Đã chạy và actual đáp ứng expected trong điều kiện đã ghi | Đăng nhập thành công, session hợp lệ |
| **Fail** | Đã chạy và actual không đáp ứng expected có căn cứ | Giỏ không lưu sản phẩm dù API báo thành công |
| **Blocked** | Không thể chạy hoặc kết luận vì điều kiện bên ngoài/test basis chưa sẵn sàng | Sandbox thanh toán không truy cập được |
| **Not run** | Chưa thực hiện test | Test trên mobile chưa được chạy trong lượt smoke desktop |
| **Skipped** | Chủ động bỏ qua theo quy tắc/điều kiện có ghi | Test payment bỏ qua vì build không chứa payment feature |

Không gộp blocked, not run hoặc skipped vào pass. Nếu một test không chạy, báo rõ lý do và ảnh hưởng tới quyết định build.

## 14. Báo cáo kết quả smoke test

Một báo cáo ngắn cần trả lời:

- Build nào, môi trường nào, thời điểm nào?
- Smoke suite phiên bản nào và có bao nhiêu test bắt buộc?
- Bao nhiêu pass, fail, blocked, not run?
- Failure nào chặn kiểm thử tiếp?
- Có defect hoặc issue môi trường nào, owner là ai?
- Scope nào chưa được kiểm tra?
- Quyết định tiếp theo là tiếp tục, trả build hay chờ điều tra?

### 14.1. Ví dụ báo cáo

> **Build:** web-2026.12.14-rc2  
> **Môi trường:** QA  
> **Smoke suite:** smoke-web-v4  
> **Kết quả giả định:** 7 test bắt buộc; 5 pass, 1 fail, 1 blocked.  
> **Failure:** SMK-06 — tạo đơn thử trả HTTP 500, không tạo đơn. Defect SMK-DEF-014 đã được ghi nhận, chờ developer điều tra.  
> **Blocked:** kiểm tra trạng thái thanh toán sau callback vì sandbox không phản hồi.  
> **Scope chưa kiểm tra:** mobile web, hoàn tiền, mã khuyến mãi, hiệu năng và bảo mật chuyên sâu.  
> **Đề xuất trạng thái build:** chưa chuyển sang system/regression testing cho luồng checkout cho đến khi failure được xử lý và smoke được chạy lại. Các test độc lập không bị ảnh hưởng có thể tiếp tục nếu owner kiểm thử chấp thuận.

Các con số và tên build trên là **ví dụ minh họa**, không phải kết quả thực thi. Một báo cáo tốt không chỉ đưa tỷ lệ pass mà còn nêu rõ lỗi chặn và phần chưa có bằng chứng.

### 14.2. Khi nào có thể tiếp tục kiểm thử sâu?

Có thể tiếp tục khi:

- Các smoke checks bắt buộc đạt trong scope đã thống nhất.
- Không còn lỗi chặn chưa được xử lý hoặc có quyết định rõ theo quy trình.
- Môi trường và dữ liệu đủ ổn định cho hoạt động tiếp theo.
- Các test blocked có owner và kế hoạch xử lý; chúng không làm vô hiệu kết luận cho phần test độc lập.

Không nhất thiết mọi smoke test tùy chọn phải đạt trước khi kiểm thử bất kỳ phần nào. Nhưng nếu một failure ảnh hưởng tới luồng hoặc dữ liệu mà test sâu phụ thuộc, cần dừng phần liên quan để tránh kết quả không đáng tin cậy.

## 15. Các sai lầm thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ kiểm tra trang chủ tải được | Luồng cốt lõi có thể hỏng mà smoke vẫn pass | Chọn lát cắt nghiệp vụ đại diện |
| Đưa quá nhiều test chi tiết vào smoke | Lượt chạy chậm, mất mục tiêu feedback nhanh | Giữ test ngắn, ưu tiên lỗi chặn; chuyển test sâu sang suite phù hợp |
| Không ghi build ID | Không biết kết quả áp dụng cho artifact nào | Gắn mọi run với build, commit và môi trường |
| Chỉ assert HTTP 200 | Dữ liệu hoặc trạng thái nghiệp vụ có thể sai | Kiểm tra hậu điều kiện tối thiểu |
| Dùng dữ liệu chung không reset | Test phụ thuộc nhau, kết quả không ổn định | Tạo dữ liệu riêng và cleanup |
| Retry tới khi pass | Che giấu lỗi chập chờn hoặc dependency không ổn định | Ghi từng lần, điều tra nguyên nhân và giới hạn retry |
| Xem blocked là pass | Báo cáo sai mức độ bằng chứng | Tách pass/fail/blocked/not run |
| Smoke pass được xem là release approval | Bỏ qua regression, bảo mật, hiệu năng và acceptance | Chỉ dùng smoke làm cổng vào kiểm thử tiếp theo |
| Không kiểm tra khả năng sử dụng cơ bản | Kỹ thuật healthy nhưng người dùng không thể hoàn thành nhiệm vụ | Thêm quick task-based check có mục tiêu |
| Không dừng khi lỗi chặn xuất hiện | Tốn thời gian trên build không đủ điều kiện | Quy định stop criteria và dependency giữa test |

## 16. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Chọn test cho smoke suite

Một ứng dụng quản lý học tập vừa có build mới. Chức năng chính gồm đăng nhập, xem khóa học, đăng ký khóa học và mở bài học.

**Câu hỏi:** Chọn bốn đến sáu smoke checks và giải thích vì sao.

**Đáp án gợi ý:**

1. Health/readiness của ứng dụng và API.
2. Đăng nhập bằng tài khoản học viên thử.
3. Mở danh sách khóa học đang hoạt động.
4. Đăng ký một khóa học thử.
5. Mở bài học đầu tiên và xác nhận nội dung cơ bản tải được.
6. Đọc lại trạng thái đăng ký để xác minh dữ liệu đã lưu.

Các test này đi qua một lát cắt nghiệp vụ thiết yếu. Không cần đưa toàn bộ bài học, mọi loại media, thanh toán và kiểm thử tải vào smoke suite.

### Bài tập 2 — Smoke hay regression?

Sau khi sửa lỗi tính phí giao hàng, nhóm:

- Kiểm tra nhanh ba giá trị quanh ngưỡng 500.000 VND.
- Chạy lại toàn bộ bộ test giỏ hàng, mã giảm giá, checkout và hoàn tiền.
- Kiểm tra trang chính, đăng nhập và tạo đơn cơ bản trên build mới.

**Câu hỏi:** Phân loại ba hoạt động.

**Đáp án gợi ý:** Kiểm tra nhanh ba giá trị liên quan trực tiếp có thể được gọi là sanity test theo quy ước nhóm; chạy lại các test có thể bị ảnh hưởng là regression testing; kiểm tra trang chính/đăng nhập/tạo đơn cơ bản trên build mới là smoke testing.

### Bài tập 3 — Phân biệt fail và blocked

Smoke test tạo đơn trả lỗi 500. Cùng thời điểm, log cho thấy payment sandbox không thể kết nối.

**Câu hỏi:** Có nên kết luận ngay lỗi ứng dụng không?

**Đáp án gợi ý:** Chưa. Actual không đáp ứng expected, nhưng nguyên nhân có thể là dependency. Ghi bằng chứng, điều tra endpoint/health của sandbox và phân loại blocked hoặc failure theo phạm vi trách nhiệm. Nếu sau khi dependency phục hồi mà lỗi vẫn tái hiện, tiếp tục điều tra defect ứng dụng. Không tự báo pass.

### Bài tập 4 — Đánh giá smoke suite quá nhỏ

Smoke suite chỉ gọi /health và nhận HTTP 200. Build pass nhưng người dùng không đăng nhập được.

**Câu hỏi:** Thiếu điều gì trong thiết kế?

**Đáp án gợi ý:** Health check không đại diện luồng xác thực. Cần thêm một test đăng nhập bằng tài khoản test, kiểm tra session/token theo contract và có thể truy cập chức năng chính. Health endpoint cũng cần được định nghĩa rõ dependency nào nó kiểm tra.

### Bài tập 5 — Báo cáo trung thực

Smoke suite có 10 test: 8 pass, 1 fail ở checkout, 1 not run trên mobile.

**Nhiệm vụ:** Viết một câu báo cáo không gây hiểu nhầm.

**Đáp án gợi ý:** “Trên build và môi trường đã ghi nhận, 8/10 smoke tests đã chạy đạt; 1 test checkout fail và 1 test mobile chưa chạy. Build chưa đủ điều kiện chuyển toàn bộ kiểm thử checkout sang giai đoạn sâu cho đến khi failure được xử lý; kết quả mobile chưa có bằng chứng.”

### Bài tập 6 — Kiểm tra nhanh khả năng dùng được

Một người dùng thử có thể thêm sản phẩm vào giỏ nhưng không nhận ra sản phẩm đã được thêm vì không có thông báo hoặc thay đổi trạng thái dễ thấy.

**Câu hỏi:** Đây có phải lỗi smoke không? Cần ghi nhận thế nào?

**Đáp án gợi ý:** Nếu khả năng nhận biết kết quả là một phần của nhiệm vụ cốt lõi trong quick usability check, đây là vấn đề cần ghi nhận và điều tra. Ghi nhiệm vụ, người tham gia theo phạm vi được phép, bước thực hiện, điều họ quan sát/hiểu, actual UI và tiêu chí liên quan. Không suy rộng từ một người thử thành kết luận usability cho mọi người dùng; có thể cần đánh giá UX sâu hơn.

### Bài tập 7 — Quyết định có tiếp tục test không

Smoke test đăng nhập và catalog pass, nhưng test tạo đơn fail. Nhóm muốn bắt đầu kiểm thử tìm kiếm sản phẩm.

**Câu hỏi:** Có nhất thiết dừng toàn bộ kiểm thử không?

**Đáp án gợi ý:** Không nhất thiết. Nếu test tìm kiếm độc lập với checkout và môi trường/dữ liệu đủ ổn định, nhóm có thể tiếp tục phần đó theo quyết định của test owner. Tuy nhiên, không được báo build smoke toàn diện pass; checkout phải được đánh dấu fail và các test phụ thuộc luồng tạo đơn nên tạm dừng.

## 17. Checklist trước và sau lượt smoke

### Trước khi chạy

- [ ] Có build ID, artifact và môi trường rõ ràng.
- [ ] Dependency bắt buộc, health và cấu hình đã sẵn sàng.
- [ ] Tài khoản, quyền và dữ liệu test đã chuẩn bị.
- [ ] Smoke suite có mục tiêu, scope và expected result rõ.
- [ ] Test có thể chạy lặp và cleanup an toàn.
- [ ] Đã xác định điều kiện dừng khi gặp lỗi chặn.

### Sau khi chạy

- [ ] Đã ghi kết quả pass/fail/blocked/not run/skipped đúng thực tế.
- [ ] Có log, trace, thời điểm và bằng chứng liên kết với build.
- [ ] Defect/issue môi trường có mô tả, owner và bước tiếp theo.
- [ ] Scope chưa kiểm tra và giới hạn sandbox/mock được nêu rõ.
- [ ] Quyết định tiếp tục, trả build hoặc chờ xử lý được ghi nhận.
- [ ] Smoke pass không bị diễn giải thành regression, acceptance hoặc release pass.

---

## Ghi nhớ

**Smoke testing** là lượt kiểm tra ngắn, có chọn lọc sau build hoặc deploy nhằm xác định bản build có đủ hoạt động để tiếp tục kiểm thử hay không. Một smoke suite có giá trị kiểm tra các điểm thiết yếu như khởi động, health, đăng nhập, truy cập chức năng chính, thực hiện một hành động đại diện và xác minh kết quả đã lưu. **Kiểm tra nhanh khả năng dùng được** bổ sung góc nhìn nhiệm vụ: người dùng có thể bắt đầu, hiểu trạng thái và hoàn thành một thao tác cốt lõi không. Smoke khác sanity, regression và acceptance ở mục tiêu/phạm vi; pass chỉ có nghĩa các kiểm tra đã chạy đạt trong điều kiện được ghi nhận. Hãy định danh build, chuẩn bị môi trường và dữ liệu, dùng expected result rõ, lưu bằng chứng, phân biệt fail với blocked và nêu phần chưa kiểm tra. Khi đó smoke test trở thành cổng feedback hữu ích thay vì một con số xanh dễ gây hiểu nhầm.
