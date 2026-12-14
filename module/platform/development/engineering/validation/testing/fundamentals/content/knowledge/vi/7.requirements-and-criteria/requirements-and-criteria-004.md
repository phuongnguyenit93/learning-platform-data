# Tiêu chí chấp nhận và quan hệ với kết quả mong đợi

> **Chương:** Yêu cầu và tiêu chí  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá bao phủ theo rủi ro.

## 1. Vì sao tiêu chí chấp nhận phải nối được với kết quả mong đợi?

Một ứng dụng đặt vé xem phim có câu chuyện người dùng:

> “Là khách mua vé, tôi muốn giữ ghế trong một khoảng thời gian để có thể hoàn tất thanh toán mà không bị người khác lấy mất ghế.”

Nhóm sản phẩm bổ sung tiêu chí: “Khách giữ ghế thành công trong 10 phút.” QA viết test case, chạy và đánh dấu pass khi API trả về HTTP 200. Nhưng khi kiểm tra kỹ, một khách khác vẫn có thể giữ cùng ghế; đồng hồ trên giao diện còn hiển thị 10 phút dù server đã hết hạn; hoặc hệ thống tạo hai đơn khi khách bấm nút hai lần.

Vấn đề không nằm ở việc thiếu một con số test. Vấn đề là tiêu chí chấp nhận chưa mô tả đủ **hành vi có ý nghĩa**, và kết quả mong đợi của test chỉ kiểm tra một tín hiệu hẹp.

Một chuỗi kiểm thử có căn cứ cần nối được:

1. **Nhu cầu/yêu cầu:** Người dùng hoặc nghiệp vụ cần điều gì?
2. **Tiêu chí chấp nhận (acceptance criteria):** Điều kiện quan sát được nào cho thấy yêu cầu đã được đáp ứng?
3. **Điều kiện và dữ liệu kiểm thử:** Trạng thái ban đầu, đầu vào, vai trò, môi trường và tình huống nào cần thử?
4. **Kết quả mong đợi (expected result):** Với test case cụ thể, hệ thống phải thể hiện điều gì để được xem là đạt?
5. **Kết quả thực tế (actual result):** Điều gì đã quan sát sau khi thực thi?
6. **Đánh giá và quyết định:** Pass, fail, blocked hay chưa chạy; còn rủi ro và khoảng trống nào?

**Tiêu chí chấp nhận mô tả điều kiện để một yêu cầu/tính năng được chấp nhận. Expected result mô tả kết quả cụ thể cần quan sát trong một lần kiểm thử.** Chúng liên quan chặt chẽ nhưng không phải cùng một thứ.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt requirement, acceptance criteria, test condition, test case, expected result, actual result và test oracle.
- Chuyển một yêu cầu nghiệp vụ thành tiêu chí chấp nhận rõ ràng, kiểm chứng được và có thể truy vết.
- Tạo expected result cụ thể từ tiêu chí cho các trường hợp bình thường, lỗi, biên và chuyển trạng thái.
- Nhận diện tiêu chí mơ hồ, chủ quan, trùng lặp, không khả thi hoặc thiếu phạm vi quan trọng.
- Kết hợp tiêu chí với dữ liệu, môi trường, loại/cấp độ kiểm thử và mức ưu tiên theo rủi ro.
- Ghi nhận kết quả kiểm thử đủ bằng chứng để hỗ trợ xác nhận, nghiệm thu và quyết định phát hành.

## 2. Phân biệt các khái niệm trong chuỗi kiểm thử

| Khái niệm | Câu hỏi trả lời | Ví dụ với tính năng giữ ghế |
|---|---|---|
| **Requirement — yêu cầu** | Cần giải quyết nhu cầu hoặc quy tắc nào? | Khách có thể giữ ghế còn trống trong thời gian thanh toán. |
| **Acceptance criteria — tiêu chí chấp nhận** | Điều kiện nào phải đúng để yêu cầu/tính năng được chấp nhận? | Một ghế chỉ có tối đa một lượt giữ còn hiệu lực; thời hạn giữ do server xác định và hiển thị cho khách. |
| **Test condition — điều kiện kiểm thử** | Khía cạnh/tình huống nào cần được kiểm tra? | Hai khách cùng yêu cầu giữ ghế cuối cùng. |
| **Test case — trường hợp kiểm thử** | Dữ liệu, điều kiện trước, bước thực hiện và kiểm tra cụ thể là gì? | Tạo ghế A12 còn trống; gửi hai request đồng thời; kiểm tra trạng thái và dữ liệu. |
| **Expected result — kết quả mong đợi** | Với test case này, điều gì phải quan sát được? | Tối đa một request được xác nhận; không có hai lượt giữ còn hiệu lực cho A12. |
| **Actual result — kết quả thực tế** | Lần chạy đã cho kết quả gì? | Hai request đều nhận trạng thái thành công và database có hai lượt giữ. |
| **Test oracle — cơ sở xác định đúng/sai** | Dựa vào đâu để so sánh expected và actual? | Quy tắc một ghế chỉ có một lượt giữ còn hiệu lực, được đối chiếu qua API và trạng thái lưu trữ. |

### 2.1. Ví dụ chuỗi truy vết

```text
Nhu cầu:
  Khách cần thời gian hoàn tất thanh toán sau khi chọn ghế.

Requirement REQ-HOLD-01:
  Khách có thể giữ ghế còn trống trong 10 phút.

Acceptance criteria AC-HOLD-01:
  Server tạo một lượt giữ có thời điểm hết hạn sau 10 phút
  kể từ khi xác nhận giữ thành công.

Test condition:
  Lượt giữ vẫn hợp lệ trước thời điểm hết hạn.

Test case TC-HOLD-01:
  Tạo ghế A12 đang trống; yêu cầu giữ ghế tại thời điểm 10:00:00.

Expected result:
  API trả về hold ID hợp lệ; dữ liệu server ghi expiresAt = 10:10:00;
  trạng thái là HELD.

Actual result:
  [Ghi kết quả của lần chạy cụ thể]

Evaluation:
  Pass/Fail/Blocked, liên kết log, build và defect nếu có.
```

Mỗi bước bổ sung độ cụ thể. Nếu chỉ ghi “giữ ghế thành công” trong expected result, người kiểm thử có thể chỉ nhìn thông báo UI và bỏ sót lỗi lưu trạng thái hoặc thời hạn.

### 2.2. Test basis và test oracle

**Test basis** là nguồn thông tin dùng để thiết kế và đánh giá kiểm thử: yêu cầu, acceptance criteria, hợp đồng API, quy tắc nghiệp vụ, mô hình trạng thái, thiết kế, tiêu chuẩn hoặc nhu cầu người dùng.

**Test oracle** là cơ chế/căn cứ quyết định kết quả đúng hay sai. Oracle có thể là:

- Một giá trị tính toán độc lập.
- Quy tắc nghiệp vụ hoặc invariant dữ liệu.
- Hợp đồng API và schema.
- Trạng thái lưu trữ có thể đối soát.
- Kết quả của một mô hình tham chiếu.
- Tiêu chí hoàn thành tác vụ được xác định trước.

Không nên lấy chính output của chương trình đang thử làm oracle duy nhất. Ví dụ, nếu hệ thống hiển thị “Giữ ghế thành công”, điều đó không chứng minh database chỉ có một lượt giữ hợp lệ. Cần một căn cứ độc lập để xác minh.

## 3. Viết yêu cầu trước khi viết tiêu chí

Tiêu chí tốt bắt đầu từ yêu cầu đủ rõ. Một câu như “hệ thống phải nhanh, thân thiện và ổn định” nêu mong muốn nhưng chưa chỉ ra điều kiện có thể kiểm tra.

### 3.1. Tách nhu cầu, quy tắc và giải pháp

- **Nhu cầu:** Người dùng cần hoàn tất mua vé mà không mất ghế giữa quá trình thanh toán.
- **Quy tắc nghiệp vụ:** Một ghế chỉ có tối đa một lượt giữ còn hiệu lực tại một thời điểm.
- **Yêu cầu chức năng:** Khách có thể giữ một ghế còn trống; server ghi nhận thời điểm hết hạn.
- **Yêu cầu chất lượng:** Trạng thái phải nhất quán khi hai yêu cầu đến đồng thời.
- **Giải pháp thiết kế:** Có thể dùng transaction, ràng buộc duy nhất, khóa hoặc cơ chế tương đương.

Không nên biến một lựa chọn kỹ thuật cụ thể thành yêu cầu nếu chưa có lý do. “Phải dùng Redis lock” là quyết định thiết kế; “không có hai lượt giữ hợp lệ cho cùng ghế tại cùng thời điểm” là quy tắc hành vi có thể kiểm chứng độc lập với cách triển khai.

### 3.2. Dùng cấu trúc yêu cầu dễ truy vết

Một requirement nên thể hiện:

| Thành phần | Câu hỏi |
|---|---|
| ID và tên | Có mã duy nhất để liên kết test/defect không? |
| Chủ thể và hành động | Ai thực hiện hành động nào? |
| Điều kiện | Trong trạng thái, vai trò, thời điểm hoặc bối cảnh nào? |
| Kết quả | Hệ thống phải làm gì hoặc bảo đảm điều gì? |
| Ngoại lệ | Khi nào từ chối, chuyển trạng thái hoặc phục hồi? |
| Lý do/nguồn | Nhu cầu, quy định, hợp đồng hoặc rủi ro nào tạo ra yêu cầu? |
| Mức ưu tiên | Hậu quả nếu không đáp ứng là gì? |

Ví dụ:

> **REQ-HOLD-02:** Khi một ghế đang có lượt giữ chưa hết hạn, hệ thống phải từ chối yêu cầu giữ ghế đó từ khách khác và giữ nguyên lượt giữ hiện tại.

Yêu cầu này có chủ thể, điều kiện và kết quả rõ hơn “không cho đặt trùng”.

## 4. Đặc điểm của acceptance criteria tốt

Tiêu chí chấp nhận không cần dài, nhưng phải giúp các bên thống nhất **điều kiện đạt** và có thể kiểm chứng.

### 4.1. Rõ nghĩa và đơn nghĩa

Tránh các từ như “nhanh”, “dễ”, “hợp lý”, “ổn định”, “đầy đủ”, “thân thiện” nếu không có cách đánh giá được thống nhất.

| Tiêu chí mơ hồ | Cách viết cụ thể hơn |
|---|---|
| Trang giữ ghế tải nhanh. | Trên môi trường và mức tải đã thống nhất, p95 thời gian phản hồi của API giữ ghế không vượt ngưỡng mục tiêu. |
| Người dùng thấy thông báo phù hợp. | Sau khi giữ thành công, UI hiển thị trạng thái “Đang giữ chỗ, chưa thanh toán” cùng thời điểm hết hạn. |
| Không bao giờ bán trùng. | Với hai yêu cầu đồng thời cho cùng ghế, hệ thống không tạo hơn một lượt giữ còn hiệu lực. |
| Lỗi được xử lý tốt. | Khi dịch vụ thanh toán timeout, trạng thái giao dịch có thể truy vấn lại và hệ thống không phát sinh lần thu tiền thứ hai cho cùng yêu cầu. |

Ngưỡng định lượng cần có **đơn vị, phạm vi, môi trường, điều kiện tải và cách đo**. Không tự đặt ngưỡng thay cho product owner hoặc bên nghiệp vụ khi chưa có căn cứ.

### 4.2. Có thể quan sát và kiểm chứng

Một tiêu chí cần chỉ ra bằng chứng nào có thể chứng minh nó đạt:

- Trạng thái/giá trị cụ thể.
- Sự kiện hoặc hành vi có thể quan sát.
- Dữ liệu trước và sau.
- Mốc thời gian hoặc điều kiện biên.
- Đầu ra cho người dùng.
- Phép đo và phương pháp đo đã thống nhất.

Ví dụ, “khách cảm thấy yên tâm” không phải expected result có thể đo trực tiếp. Có thể chuyển thành các mục tiêu quan sát: khách nhận biết trạng thái đơn, biết giao dịch có hoàn tất không, tìm được cách tra cứu lại. Sau đó dùng thử tác vụ, phỏng vấn hoặc đo lường phù hợp; không khẳng định một chỉ số duy nhất đại diện hoàn toàn cho cảm giác.

### 4.3. Đủ nhỏ để kiểm tra nhưng không tách rời ngữ cảnh

Tiêu chí nên tránh gom nhiều hành vi độc lập vào một câu. Ví dụ “giữ ghế, thanh toán, gửi vé, hoàn tiền đều hoạt động” khó xác định phần nào fail.

Có thể tách thành:

1. Hệ thống tạo lượt giữ hợp lệ.
2. Hệ thống không cho giữ trùng.
3. Hệ thống chuyển trạng thái khi thanh toán thành công.
4. Hệ thống không phát hành vé khi thanh toán thất bại.
5. Hệ thống gửi/tra cứu vé theo quy tắc sau thanh toán.

Tuy nhiên, vẫn cần một tiêu chí end-to-end hoặc acceptance scenario để chứng minh **các hành vi kết hợp thành một hành trình đúng**.

### 4.4. Có thể đạt và có thể kiểm tra trong điều kiện xác định

Một tiêu chí như “hệ thống luôn phản hồi tức thời trong mọi điều kiện mạng” không thực tế. Cần xác định tải, môi trường, giới hạn mạng, cách đo và hành vi khi vượt giới hạn.

Nếu không thể kiểm thử trực tiếp một điều kiện, phải nêu giả định hoặc bằng chứng thay thế, chẳng hạn review thiết kế, phân tích, mô phỏng, test fault injection hoặc giám sát sau phát hành.

### 4.5. Có nguồn gốc và khả năng thay đổi được quản lý

Mỗi tiêu chí nên truy vết về yêu cầu, nhu cầu, rủi ro hoặc quy định. Khi thay đổi, cần biết:

- Ai yêu cầu và vì sao?
- Tiêu chí cũ và mới khác nhau ở đâu?
- Test case, dữ liệu và oracle nào cần cập nhật?
- Có ảnh hưởng tương thích ngược, người dùng hiện tại hoặc báo cáo trước đây không?
- Ai chấp thuận thay đổi?

Không sửa expected result chỉ để làm một test đang fail chuyển thành pass. Nếu yêu cầu thay đổi hợp lệ, cần ghi lại quyết định, phiên bản tiêu chí và bằng chứng đánh giá lại.

## 5. Acceptance criteria khác Definition of Done và test case

Ba khái niệm này liên quan nhưng phục vụ mục đích khác nhau.

| Khái niệm | Phạm vi | Ví dụ |
|---|---|---|
| **Acceptance criteria** | Điều kiện chấp nhận của một yêu cầu/tính năng cụ thể. | Một ghế chỉ có một lượt giữ còn hiệu lực; thời hạn hiển thị nhất quán. |
| **Definition of Done (DoD)** | Chuẩn chung của nhóm cho việc hoàn thành một hạng mục/sản phẩm gia tăng. | Code review xong, test bắt buộc đạt, tài liệu cập nhật, không còn lỗi blocker. |
| **Test case** | Cách thực thi một kiểm tra cụ thể với dữ liệu và expected result. | Tạo hai request đồng thời cho ghế A12 và đối chiếu trạng thái. |

DoD không thay thế tiêu chí chấp nhận. Một tính năng có thể đáp ứng DoD của nhóm nhưng chưa đạt acceptance criteria của nghiệp vụ; ngược lại, một tiêu chí chức năng có thể pass nhưng chưa hoàn thành các điều kiện chất lượng chung như bảo mật, review hoặc tài liệu.

Acceptance criteria cũng không phải danh sách mọi test case. Một tiêu chí có thể sinh nhiều test case: dữ liệu hợp lệ, không hợp lệ, biên, trạng thái lỗi, quyền truy cập, retry và đồng thời.

## 6. Viết tiêu chí theo Given / When / Then

Một cách phổ biến để mô tả hành vi là **Given / When / Then**:

- **Given:** Bối cảnh và điều kiện ban đầu.
- **When:** Hành động hoặc sự kiện xảy ra.
- **Then:** Kết quả quan sát được.

Ví dụ:

```gherkin
Feature: Giữ ghế trước khi thanh toán

  Scenario: Giữ ghế đang trống thành công
    Given ghế A12 đang ở trạng thái AVAILABLE
    And khách H1 đã đăng nhập hợp lệ
    When khách H1 yêu cầu giữ ghế A12
    Then hệ thống tạo một lượt giữ cho khách H1
    And thời điểm hết hạn được ghi nhận là 10 phút sau khi giữ thành công
    And ghế A12 không thể được giữ đồng thời bởi khách khác

  Scenario: Từ chối khách thứ hai khi ghế còn đang được giữ
    Given ghế A12 đang được khách H1 giữ và chưa hết hạn
    When khách H2 yêu cầu giữ ghế A12
    Then hệ thống từ chối yêu cầu của khách H2 theo hợp đồng
    And lượt giữ của khách H1 vẫn còn hiệu lực
```

Ví dụ là **minh họa**, cần thống nhất cách tính mốc hết hạn, mã lỗi và dữ liệu trạng thái trong hệ thống thật.

### 6.1. Given/When/Then không thay thế đặc tả đầy đủ

Gherkin giúp câu chữ dễ đọc và có thể tự động hóa, nhưng nếu tiêu chí không rõ thì cú pháp vẫn không cứu được. Ví dụ “Then hệ thống hoạt động tốt” không có oracle. Không phải mọi acceptance criteria đều phải viết bằng Gherkin; bảng quy tắc, ví dụ dữ liệu, state transition hoặc điều kiện phi chức năng có thể rõ hơn.

### 6.2. Tiêu chí theo bảng quyết định

Với thanh toán, kết quả phụ thuộc trạng thái giữ ghế và phản hồi từ cổng:

| Ghế còn giữ hợp lệ? | Thanh toán thành công? | Hành vi mong đợi minh họa |
|---|---|---|
| Có | Có | Xác nhận đơn, chuyển ghế sang SOLD và phát hành vé theo quy tắc. |
| Có | Không | Không phát hành vé; giữ hoặc giải phóng ghế theo chính sách đã định. |
| Không | Có | Không được âm thầm phát hành vé cho ghế đã hết hạn; xử lý giao dịch theo quy trình an toàn và đối soát. |
| Không | Không | Thông báo trạng thái phù hợp; không tạo vé. |

Bảng này buộc nhóm làm rõ các tổ hợp mà câu “thanh toán thành công thì phát hành vé” có thể bỏ sót.

## 7. Từ acceptance criteria suy ra expected result

Đây là bước quan trọng nhất khi thiết kế kiểm thử: **không sao chép nguyên văn tiêu chí vào mọi expected result**. Phải cụ thể hóa cho từng test condition.

### 7.1. Quy trình chuyển đổi

1. Chọn tiêu chí và xác định ID.
2. Xác định điều kiện trước, vai trò, dữ liệu và trạng thái.
3. Chọn một biến thể: bình thường, lỗi, biên, chuyển trạng thái, tương tác hoặc quyền truy cập.
4. Xác định đầu ra có thể quan sát: response, dữ liệu lưu, sự kiện, trạng thái UI, side effect.
5. Xác định oracle độc lập hoặc phép đối soát.
6. Ghi rõ expected result cho **trường hợp cụ thể** và điều kiện pass/fail.

### 7.2. Ví dụ chuyển một tiêu chí thành nhiều test

**AC-HOLD-01:** Một ghế chỉ có tối đa một lượt giữ còn hiệu lực tại một thời điểm.

| Test ID | Điều kiện và thao tác | Expected result cụ thể |
|---|---|---|
| `TC-HOLD-01` | Ghế A12 đang trống; H1 gửi yêu cầu giữ. | Một lượt giữ hợp lệ cho H1 được tạo; A12 chuyển sang trạng thái HELD. |
| `TC-HOLD-02` | A12 đang được H1 giữ; H2 gửi yêu cầu. | H2 không nhận được lượt giữ thành công; lượt giữ của H1 không bị thay thế. |
| `TC-HOLD-03` | H1 gửi lại cùng yêu cầu do timeout client. | Kết quả không tạo lượt giữ trùng; phản hồi tuân thủ quy tắc idempotency đã quy định. |
| `TC-HOLD-04` | H1 và H2 gửi yêu cầu đồng thời khi A12 trống. | Tối đa một yêu cầu thành công; database không có hai lượt giữ còn hiệu lực. |
| `TC-HOLD-05` | Lượt giữ H1 vừa hết hạn, H2 gửi yêu cầu. | Hành vi theo quy tắc hết hạn đã thống nhất; nếu cho phép, H2 nhận một lượt giữ mới hợp lệ. |

Một test case có thể có nhiều expected result liên quan. Ví dụ `TC-HOLD-04` cần kiểm tra response của cả hai request **và** trạng thái dữ liệu cuối. Nếu chỉ kiểm tra một response, test có thể bỏ sót lỗi.

### 7.3. Expected result cần nêu được phạm vi quan sát

Với test case dịch vụ, có thể cần:

- **Response:** HTTP status, body, mã lỗi, header hoặc message.
- **Persistence:** bản ghi được tạo/cập nhật/xóa ra sao.
- **Invariant:** số lượng, tính duy nhất, tổng tiền hoặc quan hệ trạng thái.
- **Side effect:** event, email, giao dịch ngoài, tác vụ nền.
- **Thời gian:** deadline, timeout, thời điểm retry hoặc độ trễ theo tiêu chí.
- **Bảo mật:** người gọi nào được/không được truy cập tài nguyên.

Không phải test nào cũng kiểm tra mọi lớp. Chọn lớp quan sát theo rủi ro, nhưng không bỏ qua tác động quan trọng của yêu cầu.

## 8. Expected result phải đủ cụ thể để phân biệt pass và fail

### 8.1. Tránh expected result chỉ lặp lại hành động

| Expected result yếu | Expected result hữu ích hơn |
|---|---|
| Hệ thống xử lý yêu cầu. | API trả về hold ID; database ghi đúng customer, seat và expiresAt; trạng thái ghế là HELD. |
| Hiển thị thông báo lỗi. | Khi ghế đã được giữ bởi người khác, UI thông báo ghế không còn khả dụng và không hiển thị khách đang giữ. |
| Thanh toán được thực hiện. | Với giao dịch thành công, một payment reference được liên kết với một đơn; số tiền bằng số tiền đã xác nhận; không phát sinh charge trùng khi retry. |
| Thời gian hoạt động tốt. | p95 của endpoint dưới ngưỡng đã được phê duyệt, tại tải, môi trường và khoảng đo đã ghi. |
| Dữ liệu đúng. | Số lượng vé phát hành bằng số ghế được thanh toán thành công; không có vé trùng theo order ID. |

### 8.2. Expected result phải thống nhất giữa các lớp

Ví dụ, sau thanh toán thành công:

| Lớp | Kết quả mong đợi |
|---|---|
| API | Trả về trạng thái đơn theo hợp đồng. |
| Database | Đơn được đánh dấu thanh toán thành công; ghế chuyển sang SOLD. |
| Payment | Có một giao dịch được xác nhận theo payment reference. |
| Ticket service | Phát hành số vé tương ứng, không trùng. |
| UI/email | Khách nhìn thấy trạng thái hoàn tất và thông tin vé chính xác. |

Nếu các lớp không thể được quan sát trong một test, cần test tích hợp/đối soát khác. Không nên giả định một phản hồi HTTP chứng minh toàn bộ chuỗi đã hoàn tất.

### 8.3. Không biến giả định thành tiêu chí

Nếu chưa có quyết định về điều gì xảy ra khi thanh toán thành công sau khi giữ ghế hết hạn, QA không nên tự chọn “tự động hoàn tiền” hoặc “phát hành vé”. Cần:

1. Ghi câu hỏi chưa được quyết định.
2. Xác định tác động nếu mỗi phương án xảy ra.
3. Hỏi product owner/nghiệp vụ/đối tác có thẩm quyền.
4. Ghi quyết định và cập nhật yêu cầu/acceptance criteria.
5. Tạo test case và expected result theo quyết định đã thống nhất.

**Không có expected result đáng tin cậy nếu chưa có căn cứ thống nhất.** Test trong trường hợp đó nên được đánh dấu cần làm rõ hoặc blocked bởi quyết định nghiệp vụ, thay vì đoán.

## 9. Thiết kế tiêu chí cho lỗi, biên và trạng thái

Yêu cầu thường mô tả luồng bình thường. Một tiêu chí đủ dùng cần cân nhắc cả các trường hợp có thể gây failure.

### 9.1. Phân vùng tương đương

Với số lượng vé được phép mua từ 1 đến 6:

| Phân vùng | Dữ liệu mẫu | Kết quả mong đợi |
|---|---|---|
| Hợp lệ | 1, 3, 6 | Chấp nhận theo quy tắc. |
| Dưới ngưỡng | 0, -1 | Từ chối đầu vào. |
| Trên ngưỡng | 7, 10 | Từ chối hoặc yêu cầu chia giao dịch theo chính sách. |
| Sai định dạng | `"abc"`, `null`, số thập phân | Xử lý theo hợp đồng đầu vào. |

Không cần thử mọi giá trị nếu các phần tử trong cùng phân vùng có hành vi tương đương theo căn cứ; vẫn cần kiểm tra giá trị biên.

### 9.2. Giá trị biên

Nếu số lượng tối đa là 6, các giá trị 5, 6, 7 có giá trị cao hơn nhiều giá trị ngẫu nhiên ở giữa. Với thời gian giữ 10 phút, cần làm rõ và kiểm tra:

- Trước mốc hết hạn.
- Đúng tại mốc hết hạn.
- Sau mốc hết hạn.
- Yêu cầu bắt đầu trước mốc nhưng hoàn tất sau mốc.
- Client clock khác server clock.

Expected result tại mốc đúng 10:00 phải xuất phát từ quy tắc được duyệt, không phải suy đoán của người viết test.

### 9.3. Chuyển trạng thái

Với state machine, tiêu chí cần xác định:

- Trạng thái đầu.
- Sự kiện/kích hoạt.
- Điều kiện cho phép.
- Trạng thái đích.
- Tác động phụ.
- Chuyển trạng thái không hợp lệ và cách phản hồi.

Ví dụ:

```text
AVAILABLE --hold succeeds--> HELD
HELD --payment succeeds--> SOLD
HELD --expires--> EXPIRED
EXPIRED --new valid hold--> HELD (new hold ID)
SOLD --hold request--> REJECTED
```

Đây là mô hình minh họa. Nếu hệ thống có trạng thái `PAYMENT_PENDING`, `CANCELLED` hoặc `REFUND_PENDING`, cần đưa vào khi có liên quan đến yêu cầu và rủi ro.

### 9.4. Bảo mật và quyền truy cập

Một tiêu chí không nên chỉ nói “người dùng đã đăng nhập mới đặt vé”. Cần làm rõ:

- Ai được thao tác với tài nguyên nào?
- Có được truy cập đơn/ghế của người dùng khác không?
- Nếu sửa ID trong URL hoặc request body thì hệ thống phản ứng ra sao?
- Token hết hạn, bị thu hồi hoặc sai vai trò được xử lý thế nào?
- Log có vô tình chứa dữ liệu nhạy cảm không?

Expected result cần kiểm tra **cả từ chối truy cập** lẫn việc không tạo side effect trái phép. Một API trả 403 nhưng vẫn tạo bản ghi phía sau không đáp ứng tiêu chí bảo mật.

## 10. Kết hợp tiêu chí chức năng và phi chức năng

Tiêu chí chấp nhận có thể liên quan:

| Nhóm tiêu chí | Nội dung cần xác định | Ví dụ kết quả mong đợi |
|---|---|---|
| Chức năng | Hệ thống làm đúng hành vi nghiệp vụ nào? | Ghế giữ hợp lệ không thể bị khách khác giữ. |
| Hiệu năng | Mức tải, thời gian phản hồi, throughput và tỷ lệ lỗi? | p95 endpoint giữ ghế đạt ngưỡng đã duyệt ở 200 request/giây trên môi trường xác định. |
| Bảo mật | Quyền, dữ liệu, xác thực và kiểm soát? | Khách A không đọc được đơn của khách B; không có side effect. |
| Độ tin cậy | Hành vi khi timeout, retry, lỗi phụ thuộc? | Gửi lại cùng yêu cầu không tạo lượt giữ hoặc charge trùng. |
| Tương thích | Thiết bị/trình duyệt/phiên bản nào được hỗ trợ? | Hành trình hoàn tất trên ma trận thiết bị đã thống nhất. |
| Khả dụng/trợ năng | Người dùng mục tiêu có hiểu và hoàn thành tác vụ? | Trạng thái giữ chỗ và thời hạn được truyền đạt rõ qua UI và công nghệ hỗ trợ. |
| Vận hành/khả năng phục hồi | Phát hiện, khôi phục và đối soát ra sao? | Cảnh báo khi có lượt giữ treo hoặc trạng thái thanh toán không nhất quán. |

Các tiêu chí định lượng cần ghi **điều kiện đo**. Ví dụ “p95 dưới 300 ms” phải chỉ rõ endpoint, tải, cấu hình, thời gian chạy, dữ liệu và percentile được tính từ mẫu nào. Nếu không, hai nhóm có thể cùng nói “đạt” nhưng dựa trên hai phép đo không so sánh được.

## 11. Ưu tiên tiêu chí và test theo rủi ro

Không phải mọi tiêu chí có cùng mức quan trọng. Hãy đánh giá hậu quả nếu không đạt, khả năng/phạm vi phơi nhiễm, khả năng phát hiện và mức chắc chắn của bằng chứng.

### 11.1. Ma trận minh họa

| ID | Tiêu chí | Hậu quả nếu sai | Ưu tiên kiểm thử |
|---|---|---|---|
| `AC-HOLD-01` | Một ghế không có hai lượt giữ còn hiệu lực. | Bán trùng, hủy đơn, mất uy tín. | Rất cao |
| `AC-PAY-02` | Retry không tạo charge hoặc đơn trùng. | Thu tiền nhiều lần, đối soát phức tạp. | Rất cao |
| `AC-AUTH-03` | Người dùng không xem được đơn của người khác. | Rò rỉ dữ liệu cá nhân. | Rất cao |
| `AC-UI-04` | Thông báo thời hạn giữ dễ hiểu. | Khách nhầm trạng thái, bỏ dở hoặc thao tác sai. | Cao |
| `AC-THEME-05` | Màu nút theo bộ nhận diện. | Tác động thẩm mỹ, có thể có tác động nhận diện/thương hiệu. | Tùy ngữ cảnh |

Thứ tự là minh họa. Cần xác định theo chính sách, lĩnh vực và người dùng thật. Không dùng điểm số rủi ro tự tạo như xác suất chính xác nếu không có dữ liệu.

### 11.2. Dùng ưu tiên để chọn bằng chứng

- Tiêu chí tác động cao cần oracle mạnh và kiểm thử ở đúng ranh giới có thể xảy ra failure.
- Tiêu chí có dependency hoặc concurrency cần integration/system test thay vì chỉ unit test.
- Tiêu chí về trải nghiệm cần quan sát người dùng; test UI assertion không thay thế validation.
- Tiêu chí chưa đủ rõ phải được làm rõ trước khi đánh dấu pass.
- Tiêu chí blocked/not run phải được báo như khoảng trống, không tính là đã đạt.

### 11.3. Coverage phải có định nghĩa

Có thể theo dõi:

- **Requirement coverage:** yêu cầu nào đã có test liên kết?
- **Criteria coverage:** từng acceptance criterion có trường hợp kiểm thử nào và trạng thái gì?
- **Scenario coverage:** các tình huống rủi ro/biên/lỗi nào đã thực thi?
- **Code coverage:** phần mã/nhánh được thực thi trong phạm vi test.

Các thước đo không thay thế nhau. Ví dụ, 100% acceptance criteria có ít nhất một test liên kết không có nghĩa mọi biến thể đã chạy; 100% code coverage không chứng minh expected result đúng. Báo cáo phải nêu **mẫu số, trạng thái thực thi và giới hạn**.

## 12. Quản lý thay đổi tiêu chí

Yêu cầu có thể thay đổi sau phản hồi người dùng, thay đổi chính sách, phát hiện rủi ro hoặc giới hạn kỹ thuật. Khi tiêu chí thay đổi, cần xem lại toàn bộ chuỗi:

1. Ghi lý do và người chấp thuận thay đổi.
2. Lưu phiên bản/ID của tiêu chí cũ và mới.
3. Xác định test case nào hết hiệu lực, cần sửa hoặc bổ sung.
4. Đánh giá dữ liệu và môi trường có cần cập nhật không.
5. Chọn regression cho các hành vi phụ thuộc.
6. Ghi lại kết quả và giới hạn mới.

Ví dụ: thời gian giữ ghế đổi từ 10 phút thành 8 phút. Không chỉ sửa con số trong UI; cần cập nhật server expiry, API, scheduler, thông báo, test giá trị biên, luồng thanh toán và các tài liệu liên quan. Nếu chỉ UI hiển thị 8 phút nhưng server vẫn giữ 10 phút, tiêu chí không được đáp ứng.

### 12.1. Không sửa expected result để che failure

Khi test fail, quy trình đúng:

- Xác minh test có dùng đúng build, dữ liệu, môi trường và tiêu chí hiện hành không.
- Nếu test lỗi, sửa test có căn cứ và lưu lý do.
- Nếu sản phẩm lỗi, tạo defect và giữ bằng chứng.
- Nếu tiêu chí sai/mơ hồ, làm rõ và ghi quyết định thay đổi; chạy lại các test chịu ảnh hưởng.

Mọi điều chỉnh expected result phải có nguồn gốc. Không đổi expected chỉ vì actual đang khác.

## 13. Kết quả kiểm thử và bằng chứng cần ghi

Một lần thực thi test case cần lưu tối thiểu:

| Trường | Nội dung |
|---|---|
| Test ID và criterion ID | Liên kết test với tiêu chí được xác minh. |
| Build/commit | Phiên bản thực sự đã chạy. |
| Môi trường/cấu hình | Staging, database, service, feature flags, trình duyệt. |
| Dữ liệu và điều kiện trước | Người dùng, trạng thái ghế, giá, thời gian, giao dịch. |
| Bước thực hiện | Thao tác/request, thứ tự và thời điểm. |
| Expected result | Kết quả cụ thể theo oracle đã thống nhất. |
| Actual result | Quan sát thực tế, log, trạng thái và phép đối soát. |
| Status | Pass, fail, blocked hoặc not run theo quy ước nhóm. |
| Evidence/defect | Link log/trace/ảnh đã che dữ liệu nhạy cảm, mã defect. |

### 13.1. Phân biệt các trạng thái

- **Pass:** đã thực thi và actual đáp ứng expected trong phạm vi ghi nhận.
- **Fail:** đã thực thi và actual không đáp ứng expected; cần phân tích failure/defect hoặc vấn đề test.
- **Blocked:** không thể hoàn tất vì điều kiện cản trở như môi trường, tài khoản hoặc dependency.
- **Not run:** chưa thực thi tại thời điểm báo cáo.

Blocked và not run không thể được diễn giải là pass. Một test pass trên staging không tự chứng minh production giống staging.

### 13.2. Ví dụ một defect từ expected result không đạt

**Test:** `TC-HOLD-04` gửi hai yêu cầu đồng thời cho ghế A12.

- Expected: tối đa một request được xác nhận; database có tối đa một lượt giữ còn hiệu lực.
- Actual: cả hai response đều thành công; hai bản ghi HELD cùng tồn tại.
- Kết quả: **Fail**.
- Bằng chứng: build `rc-4`, hai request ID, thời gian gửi, bản ghi DB và log transaction.
- Rủi ro: bán trùng ghế, hủy đơn hoặc phải hoàn tiền.
- Hành động: tạo defect, điều tra race condition, sửa và chạy confirmation + regression.

Expected result giúp xác định failure có ý nghĩa, còn evidence cho phép nhóm khác tái hiện và kiểm chứng.

## 14. Những lỗi thường gặp khi viết tiêu chí và expected result

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Tiêu chí chỉ có từ “nhanh”, “dễ”, “ổn định”. | Mỗi người diễn giải khác nhau, không có oracle. | Thống nhất điều kiện, ngưỡng, phương pháp đo hoặc hành vi quan sát. |
| Acceptance criteria chỉ mô tả happy path. | Bỏ sót lỗi, biên, quyền, retry và trạng thái. | Bổ sung kịch bản rủi ro cao và điều kiện ngoại lệ. |
| Expected result chỉ ghi HTTP 200. | Có thể bỏ sót dữ liệu hoặc side effect sai. | Kiểm tra trạng thái, persistence, invariants và tác động liên quan. |
| Tiêu chí gộp nhiều chức năng. | Khó khoanh vùng phần fail và khó truy vết. | Tách tiêu chí độc lập, vẫn giữ test end-to-end cho hành trình. |
| Expected result dựa vào suy đoán. | QA và dev có thể bất đồng mà không có căn cứ. | Làm rõ requirement với người sở hữu nghiệp vụ. |
| Tiêu chí thay đổi nhưng test không cập nhật. | Test suite kiểm tra một phiên bản yêu cầu đã lỗi thời. | Quản lý phiên bản, phân tích ảnh hưởng và regression. |
| Chỉ đo coverage số lượng. | Tập test có thể lớn nhưng bỏ sót rủi ro trọng yếu. | Đánh giá theo requirement/scenario/risk và chất lượng oracle. |
| Ghi “Pass” mà không lưu evidence. | Không thể tái hiện, audit hoặc xác minh sau thay đổi. | Lưu build, dữ liệu, expected/actual, log và thời điểm. |
| Đánh đồng DoD và acceptance criteria. | Tiêu chuẩn chung của nhóm che lấp điều kiện nghiệp vụ cụ thể. | Theo dõi riêng DoD và tiêu chí của từng yêu cầu. |

## 15. Bài tập thực hành

### Tình huống

Một website thương mại điện tử có yêu cầu:

> “Khách hàng có thể áp dụng mã giảm giá cho đơn hàng đủ điều kiện.”

Nhóm QA nhận được test case:

- Given khách có giỏ hàng.
- When nhập mã giảm giá.
- Then hệ thống hiển thị thành công.

Test pass vì UI hiện “Áp dụng mã thành công”. Sau đó phát hiện số tiền thu vẫn là giá chưa giảm; một số mã hết hạn vẫn được chấp nhận.

**Yêu cầu:**

1. Chỉ ra điểm mơ hồ/thiếu trong requirement và acceptance criteria hiện tại.
2. Viết ít nhất ba acceptance criteria cụ thể.
3. Tạo expected result cho một trường hợp hợp lệ, một trường hợp hết hạn và một trường hợp không đủ điều kiện.
4. Xác định oracle cần kiểm tra ở UI, API và dữ liệu đơn hàng.
5. Nêu một rủi ro còn lại nếu chỉ chạy unit test hàm tính giảm giá.

### Gợi ý lời giải

**Các điểm cần làm rõ:** điều kiện tối thiểu của đơn, thời gian hiệu lực, phạm vi sản phẩm, số lần dùng, mức giảm tối đa, cách làm tròn, phí vận chuyển/thuế và quy tắc cộng dồn mã. Không tự giả định các quy tắc này.

Ví dụ acceptance criteria (giả định được nghiệp vụ chấp thuận):

- **AC-DISC-01:** Mã còn hiệu lực và đơn đáp ứng điều kiện tối thiểu được chấp nhận; tổng tiền được tính theo mức giảm đã cấu hình.
- **AC-DISC-02:** Mã đã hết hạn bị từ chối; đơn giữ nguyên số tiền trước khi áp dụng mã.
- **AC-DISC-03:** Đơn không đạt mức tối thiểu bị từ chối; UI giải thích điều kiện chưa đáp ứng và không ghi nhận mã vào đơn.

Expected result:

| Test | Dữ liệu giả định | Expected result |
|---|---|---|
| Hợp lệ | Đơn 500.000 đồng; mã giảm 10%; không có phí khác theo ví dụ. | API trả discount 50.000 đồng; total 450.000 đồng; UI và dữ liệu đơn khớp. |
| Hết hạn | Mã hết hiệu lực tại thời điểm server xử lý. | API từ chối theo mã lỗi hợp đồng; total không đổi; đơn không ghi mã thành công. |
| Không đủ điều kiện | Đơn 80.000 đồng; điều kiện tối thiểu 100.000 đồng. | API từ chối; UI giải thích điều kiện; không có discount được áp dụng. |

Oracle nên đối chiếu **quy tắc nghiệp vụ, response API, dữ liệu đơn và số tiền cuối**. Nếu chỉ unit test hàm tính giảm giá, vẫn có thể bỏ sót service truyền sai giá trị, áp dụng mã hết hạn do timezone, UI hiển thị sai hoặc payment thu số tiền không khớp.

## 16. Checklist trước khi duyệt tiêu chí chấp nhận

### Chất lượng yêu cầu

- [ ] Yêu cầu có ID, nguồn gốc, chủ sở hữu và lý do nghiệp vụ?
- [ ] Chủ thể, hành động, điều kiện và kết quả được mô tả rõ?
- [ ] Thuật ngữ và trạng thái được dùng nhất quán?
- [ ] Các quy tắc ngoại lệ, quyền, lỗi và mốc biên quan trọng đã được xem xét?

### Chất lượng tiêu chí

- [ ] Mỗi tiêu chí có thể quan sát/kiểm chứng và có oracle?
- [ ] Không còn từ mơ hồ nếu chưa định nghĩa cách đánh giá?
- [ ] Tiêu chí đủ nhỏ để xác định phần đạt/fail?
- [ ] Có liên kết đến nhu cầu, yêu cầu và rủi ro?
- [ ] Các tiêu chí chức năng và phi chức năng quan trọng được xem xét?

### Expected result và test case

- [ ] Expected result cụ thể cho dữ liệu và điều kiện của từng test?
- [ ] Kiểm tra đủ response, trạng thái, dữ liệu và side effect theo rủi ro?
- [ ] Có trường hợp bình thường, lỗi, biên, chuyển trạng thái và quyền truy cập?
- [ ] Dữ liệu, môi trường, build và phụ thuộc được ghi?
- [ ] Có thể tái hiện và phân biệt pass/fail?

### Thực thi và thay đổi

- [ ] Kết quả actual có bằng chứng, test ID và build?
- [ ] Pass/fail/blocked/not run được phân biệt rõ?
- [ ] Khi tiêu chí đổi, test và expected result liên quan được cập nhật?
- [ ] Defect và khoảng trống rủi ro có owner/hành động tiếp theo?

## 17. Ghi nhớ

**Acceptance criteria định nghĩa điều kiện để yêu cầu được chấp nhận; expected result định nghĩa kết quả cụ thể cần quan sát trong một test case.** Tiêu chí là cầu nối giữa nhu cầu và kiểm thử; expected result biến cầu nối ấy thành phép kiểm tra có thể thực thi và đánh giá.

Một tiêu chí tốt cần rõ nghĩa, quan sát được, truy vết được, có thể đạt và có căn cứ. Một expected result tốt cần gắn với dữ liệu, điều kiện, oracle và phạm vi quan sát. Khi hai phần này thống nhất, kết quả pass/fail có ý nghĩa; khi chúng mơ hồ, số lượng test lớn cũng không tạo ra bằng chứng đáng tin.

Trước khi đánh dấu một test là pass, hãy hỏi: **“Tiêu chí nào đang được xác minh? Với dữ liệu và điều kiện nào? Expected result cụ thể là gì, và oracle nào chứng minh actual đáp ứng nó?”**
