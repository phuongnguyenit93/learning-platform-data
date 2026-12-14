# Phân biệt hành vi công khai với chi tiết cài đặt có thể thay đổi

Một phép kiểm thử tốt cần bảo vệ điều người dùng, caller hoặc hệ thống phụ thuộc thực sự trông đợi. Tuy nhiên, test có thể trở nên mong manh nếu nó kiểm tra quá sâu cách phần mềm được viết: tên hàm private, thứ tự gọi helper, cấu trúc vòng lặp, số lần truy vấn nội bộ hoặc một lớp trung gian cụ thể. Khi nhóm refactor nhưng giữ nguyên hành vi, những test như vậy vẫn thất bại và tạo ra công việc sửa test không mang lại giá trị.

Ngược lại, nếu chỉ kiểm tra kết quả quá chung chung, test có thể bỏ sót lỗi trong hợp đồng hoặc tác động quan trọng. Vì vậy, người kiểm thử cần phân biệt **hành vi công khai (observable/public behavior)** với **chi tiết cài đặt (implementation detail)**, rồi chọn mức quan sát phù hợp với yêu cầu.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào cấu trúc test bền vững: kiểm tra hợp đồng và kết quả có ý nghĩa, hạn chế phụ thuộc vào những lựa chọn nội bộ có thể thay đổi khi refactor.

Sau bài học, người học có thể:

- Giải thích hành vi công khai, hợp đồng và chi tiết cài đặt.
- Xác định ranh giới quan sát của một thành phần qua API, UI, sự kiện, dữ liệu hoặc giao thức.
- Phân biệt kiểm thử black-box, white-box và cách kết hợp chúng.
- Viết assertion theo kết quả nghiệp vụ thay vì tên hàm hoặc cấu trúc nội bộ.
- Nhận diện test coupling và dấu hiệu test quá phụ thuộc implementation.
- Đánh giá một thay đổi refactor có nên làm test thất bại hay không.
- Xác định khi nào chi tiết kỹ thuật là một phần của yêu cầu, chẳng hạn hiệu năng, bảo mật, thứ tự sự kiện hoặc giao thức.
- Thiết kế test ở nhiều mức để cân bằng độ tin cậy, khả năng chẩn đoán và chi phí bảo trì.

## 1. Hành vi công khai và chi tiết cài đặt

### 1.1. Hành vi công khai là gì?

**Hành vi công khai** là điều mà một tác nhân bên ngoài có thể quan sát và dựa vào khi sử dụng một thành phần. Tác nhân đó có thể là người dùng, một API client, một dịch vụ khác, một consumer của event hoặc một thành phần trong cùng hệ thống.

Hành vi công khai thường được mô tả qua:

- Đầu vào được chấp nhận và đầu vào bị từ chối.
- Kết quả trả về và ý nghĩa của kết quả.
- Trạng thái nghiệp vụ sau thao tác.
- Dữ liệu được tạo, cập nhật hoặc không được thay đổi.
- Event, message hoặc side effect theo hợp đồng.
- Quyền và điều kiện truy cập.
- Thời gian phản hồi, giới hạn tài nguyên hoặc mức sẵn sàng nếu đó là yêu cầu.
- Các lỗi có thể quan sát và cách hệ thống phục hồi.

Ví dụ, hợp đồng của chức năng đăng ký khóa học có thể quy định: học viên đủ điều kiện và còn chỗ sẽ được đăng ký; đăng ký có trạng thái CONFIRMED; chỉ một chỗ được giữ; học viên không đủ điều kiện nhận lỗi nghiệp vụ phù hợp và không làm thay đổi sức chứa.

Đây là hành vi có ý nghĩa với caller và nghiệp vụ, bất kể bên trong dùng một service, nhiều helper, cache hay một truy vấn SQL.

### 1.2. Chi tiết cài đặt là gì?

**Chi tiết cài đặt** là lựa chọn nội bộ được dùng để thực hiện hành vi. Ví dụ:

- Tên và số lượng private helper.
- Cấu trúc vòng lặp hoặc thuật toán nội bộ chưa được quy định.
- Một lớp được tách thành hai lớp hoặc gộp lại.
- Dùng map, list, set hoặc cấu trúc dữ liệu nội bộ.
- Thứ tự gọi các hàm nội bộ không ảnh hưởng kết quả quan sát.
- Tên biến, tên file hoặc cách tổ chức package.
- Dùng cache hay tính lại giá trị nếu hợp đồng không quy định.
- Một implementation dùng một query hay nhiều query, nếu không có yêu cầu về số lần truy cập.

Những chi tiết này có thể thay đổi trong quá trình refactor mà không làm thay đổi hành vi công khai.

### 1.3. Ranh giới không phải lúc nào cũng trùng với ranh giới code

Một phương thức public không nhất thiết là toàn bộ hợp đồng. Ví dụ, API có thể trả HTTP 202 nhưng công việc tiếp tục bất đồng bộ. Hành vi công khai còn bao gồm event hoặc trạng thái cuối theo thời hạn được cam kết.

Ngược lại, một lớp nội bộ có thể trở thành ranh giới quan trọng nếu nhiều thành phần khác phụ thuộc vào interface của nó. Hợp đồng cần được xác định theo quan hệ phụ thuộc và yêu cầu, không chỉ theo modifier public/private trong ngôn ngữ lập trình.

## 2. Hợp đồng là căn cứ thiết kế test

Hợp đồng (contract) mô tả những điều caller có thể trông đợi và những nghĩa vụ caller phải tuân thủ. Nó có thể nằm trong tài liệu API, schema, tiêu chí chấp nhận, interface, quy tắc nghiệp vụ, event schema hoặc thỏa thuận giữa các nhóm.

### 2.1. Những phần thường có trong hợp đồng

| Thành phần | Nội dung cần xác định |
| --- | --- |
| Đầu vào | Trường bắt buộc, kiểu, miền giá trị, định dạng và điều kiện. |
| Kết quả | Giá trị trả về, trạng thái, mã lỗi và ý nghĩa. |
| Trạng thái | Thay đổi nào được phép, trạng thái nào phải được duy trì. |
| Side effect | Dữ liệu, event, thông báo hoặc tài nguyên bị tác động. |
| Quyền | Ai được gọi và trong phạm vi nào. |
| Thời gian | Timeout, deadline, thứ tự hoặc cam kết eventual consistency nếu có. |
| Lỗi | Cách xử lý đầu vào sai, dependency lỗi và retry. |
| Giới hạn phi chức năng | Hiệu năng, tải, bảo mật, độ sẵn sàng và khả năng tương thích. |

Không phải hợp đồng nào cũng cần mọi mục. Chỉ đưa vào những điều thực sự được yêu cầu hoặc cần để caller sử dụng thành phần an toàn.

### 2.2. Chuyển hợp đồng thành test case

Với mỗi điều khoản:

1. Xác định tác nhân và ranh giới đang được kiểm tra.
2. Chuẩn bị đầu vào hợp lệ, không hợp lệ và dữ liệu biên.
3. Xác định kết quả mong đợi từ nguồn độc lập.
4. Chọn nguồn quan sát phù hợp.
5. Xác minh cả tác động cần có và tác động bị cấm.
6. Ghi lại điều kiện môi trường và giới hạn bằng chứng.

Ví dụ, điều khoản “mỗi học viên chỉ có một đăng ký hiệu lực cho một khóa học” cần test tạo đăng ký lần đầu, gửi lặp, hai request đồng thời và kiểm tra dữ liệu lưu cuối cùng. Không cần kiểm tra một private helper tên là checkDuplicate nếu hành vi bên ngoài đã được xác minh.

### 2.3. Hợp đồng có thể tồn tại ở nhiều dạng

- **API contract:** endpoint, method, request/response, status và error schema.
- **UI behavior contract:** nội dung, thao tác, điều hướng và trạng thái người dùng nhìn thấy.
- **Domain contract:** quy tắc nghiệp vụ và bất biến.
- **Event contract:** schema, version, key, thứ tự và semantics của event.
- **Persistence contract:** dữ liệu cần được lưu bền vững và các constraint.
- **Operational contract:** hiệu năng, giới hạn tải, timeout và khả năng phục hồi.

Một test suite có thể kiểm tra các hợp đồng này ở nhiều cấp độ. Cần tránh nhầm một interface nội bộ đang tồn tại với một cam kết công khai đã được thống nhất.

## 3. Black-box và white-box testing

Hai cách tiếp cận này khác nhau ở mức thông tin được dùng để thiết kế test. Chúng bổ sung cho nhau.

### 3.1. Black-box testing

Black-box testing thiết kế test từ yêu cầu, hợp đồng hoặc hành vi quan sát được mà không cần dựa vào cấu trúc nội bộ của implementation.

Ví dụ, test API đặt hàng có thể gửi request hợp lệ và xác minh:

- Response có status đúng.
- Đơn hàng có mã và trạng thái đúng.
- Tổng tiền phù hợp.
- Người dùng không có quyền bị từ chối.
- Không tạo đơn khi dữ liệu vi phạm quy tắc.

Test vẫn có giá trị nếu service bên trong đổi thuật toán hoặc tái cấu trúc package, miễn hợp đồng không đổi.

### 3.2. White-box testing

White-box testing sử dụng hiểu biết về cấu trúc nội bộ để chọn đường đi hoặc đánh giá mức bao phủ. Ví dụ:

- Statement coverage.
- Branch coverage.
- Condition coverage.
- Đường đi qua các nhánh lỗi.
- Kiểm tra xử lý exception và cleanup.
- Phát hiện đoạn code không thể đạt tới.

White-box giúp tìm vùng code chưa được thực thi hoặc nhánh quan trọng chưa được kiểm tra. Tuy nhiên, việc chạy qua một dòng code không chứng minh kết quả nghiệp vụ đúng.

### 3.3. Kết hợp hai cách tiếp cận

Ví dụ với chức năng tính phí:

- Black-box: kiểm tra kết quả theo bảng giá, loại khách và ngưỡng miễn phí.
- White-box: xác định nhánh áp dụng thuế, giảm giá và phí vận chuyển đã được chạy.
- Mutation testing: thay toán tử tại ranh giới để xem assertion có phát hiện không.

Black-box trả lời “hành vi có đúng theo hợp đồng không?”. White-box giúp trả lời “những phần logic nào đã được thực thi và còn nhánh nào chưa được kiểm tra?”. Không nên dùng code coverage thay cho assertion về hành vi.

## 4. Observable behavior: điều gì có thể quan sát?

Hành vi công khai cần được chuyển thành tín hiệu có thể thu thập. Nguồn quan sát phụ thuộc loại thành phần và claim.

### 4.1. API và giao thức

Có thể quan sát:

- HTTP status hoặc mã kết quả giao thức.
- Response body và headers.
- Trường bắt buộc, enum và kiểu dữ liệu.
- Error code và thông điệp theo hợp đồng.
- Header xác thực, correlation ID hoặc idempotency key nếu được quy định.
- Side effect được tạo sau request.

Ví dụ, client không cần biết API gọi bao nhiêu helper. Client cần biết request hợp lệ được chấp nhận, request sai được từ chối đúng hợp đồng và dữ liệu được xử lý nhất quán.

### 4.2. UI

Có thể quan sát:

- Nội dung và trạng thái hiển thị.
- Hành động người dùng có thể thực hiện.
- Trạng thái disabled/enabled.
- Thông báo validation.
- Điều hướng và kết quả sau thao tác.
- Accessibility role và accessible name.

Một test UI bền vững thường chọn element theo role, label hoặc nội dung có ý nghĩa. Selector dựa trên vị trí DOM sâu hoặc tên class nội bộ dễ vỡ khi thiết kế giao diện thay đổi.

### 4.3. Dữ liệu và persistence

Có thể quan sát:

- Bản ghi được tạo hoặc cập nhật.
- Trạng thái và quan hệ giữa các trường.
- Constraint và tính duy nhất.
- Transaction commit hoặc rollback.
- Dữ liệu có thể đọc lại sau khi tiến trình khởi động lại nếu đó là claim.

Chỉ kiểm tra response không đủ nếu yêu cầu là dữ liệu phải được lưu bền vững.

### 4.4. Event và side effect

Có thể quan sát:

- Event được tạo đúng schema.
- Event gắn đúng aggregate hoặc correlation ID.
- Event chỉ phát khi điều kiện nghiệp vụ đạt.
- Consumer xử lý event và tạo trạng thái mong đợi.
- Không có side effect trùng ngoài hợp đồng.

Nếu hợp đồng cam kết event được phát sau commit, thứ tự này là hành vi cần kiểm tra dù implementation có thể dùng outbox, transaction hook hoặc một cơ chế khác.

### 4.5. Hiệu năng và tài nguyên

Thời gian phản hồi, số lượng kết nối, mức sử dụng bộ nhớ hoặc giới hạn thông lượng có thể là hành vi công khai nếu có yêu cầu phi chức năng. Khi đó, các số liệu này không còn là chi tiết tùy ý.

Ví dụ, nếu API phải phản hồi trong 300 ms ở tải đã định nghĩa, test cần đo latency trong môi trường và điều kiện tải phù hợp. Không nên assert số lần gọi một private helper thay cho yêu cầu hiệu năng.

## 5. Nhận diện test phụ thuộc implementation

Test coupling là mức độ test phụ thuộc vào cấu trúc hoặc cách cài đặt của sản phẩm. Một mức phụ thuộc nhất định có thể hữu ích ở unit test, nhưng coupling quá cao làm test dễ hỏng khi refactor.

### 5.1. Dấu hiệu thường gặp

- Test gọi hoặc patch nhiều hàm private.
- Test kiểm tra tên lớp, biến nội bộ hoặc cấu trúc object không thuộc hợp đồng.
- Test yêu cầu một thứ tự gọi helper cụ thể dù kết quả không phụ thuộc thứ tự đó.
- Test kiểm tra số lần truy vấn nội bộ mà không có yêu cầu hiệu năng hoặc tài nguyên.
- Test dùng snapshot toàn bộ cấu trúc nội bộ.
- Refactor không đổi kết quả nhưng làm nhiều test fail.
- Test cần thay đổi mỗi khi đổi framework, ORM hoặc cách tổ chức module.

### 5.2. Ví dụ kiểm tra implementation detail

~~~python
def test_discount_calls_helpers_in_order(mocker):
    mock_validate = mocker.patch("checkout._validate")
    mock_load = mocker.patch("checkout._load_customer")
    mock_calculate = mocker.patch("checkout._calculate")

    checkout.apply_discount(order)

    assert mock_validate.call_count == 1
    assert mock_load.call_count == 1
    assert mock_calculate.call_count == 1
    assert mock_validate.call_args_list[0] < mock_load.call_args_list[0]
~~~

Test này kiểm tra một chuỗi tương tác nội bộ. Nếu implementation gộp validate vào một domain object hoặc tải customer trước để tối ưu, test có thể fail dù kết quả giảm giá vẫn đúng. Hơn nữa, so sánh thứ tự giữa các danh sách call như ví dụ cũng không phải cách assertion thứ tự phù hợp trong nhiều framework.

### 5.3. Ví dụ kiểm tra hành vi

~~~python
def test_eligible_order_receives_discount():
    order = given_eligible_order()

    result = checkout.apply_discount(order)

    assert result.discount_amount == 20_000
    assert result.grand_total == 180_000
    assert result.status == "READY"
~~~

Test này kiểm tra kết quả mà caller quan tâm. Nó vẫn có thể Pass nếu implementation thay đổi từ nhiều helper sang một thuật toán khác nhưng giữ nguyên hợp đồng.

Các giá trị trong ví dụ là dữ liệu minh họa; expected thực tế phải được tính theo quy tắc giá và làm tròn đã xác nhận.

## 6. Ví dụ: kiểm thử API theo hợp đồng

Giả sử API tạo đơn có hợp đồng:

- Caller được phép tạo đơn khi tài khoản đang hoạt động.
- Request cần có danh sách sản phẩm và địa chỉ giao hàng.
- Response thành công trả mã đơn và trạng thái NEW.
- Tổng tiền được tính phía server.
- Nếu sản phẩm không còn hàng, request bị từ chối và không tạo đơn xác nhận.

### 6.1. Test phụ thuộc chi tiết controller

Một test có thể trực tiếp gọi private method của controller, mock service nội bộ và kiểm tra controller gọi đúng một helper. Test đó có thể hữu ích cho một unit cụ thể, nhưng không chứng minh route, middleware, serialization hoặc hợp đồng HTTP.

### 6.2. Test theo hành vi API

~~~python
def test_create_order_returns_new_order(api_client, active_customer):
    payload = {
        "items": [{"productId": "P-101", "quantity": 2}],
        "shippingAddressId": "ADDR-7"
    }

    response = api_client.post(
        "/orders",
        json=payload,
        headers=auth_header(active_customer)
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "NEW"
    assert body["orderId"]
    assert body["total"] == 200_000
~~~

Test kiểm tra hợp đồng HTTP và kết quả công khai. Trong một integration test, có thể tiếp tục đọc đơn từ database và xác minh dữ liệu được lưu. Nếu test dùng fake service, báo cáo cần nói rõ persistence thật chưa được kiểm tra.

### 6.3. Kiểm tra đầu vào không hợp lệ

~~~python
def test_create_order_rejects_inactive_customer(api_client, inactive_customer):
    response = api_client.post(
        "/orders",
        json=valid_order_payload(),
        headers=auth_header(inactive_customer)
    )

    assert response.status_code == 403
    assert response.json()["errorCode"] == "CUSTOMER_INACTIVE"
~~~

Status và error code phải khớp hợp đồng thực tế. Test có thể cần xác minh thêm rằng không tạo đơn và không giữ tồn kho.

## 7. Ví dụ: UI test bền vững trước thay đổi giao diện

Một form đăng ký có nút “Gửi đăng ký”. Nhóm thiết kế lại trang từ hai cột thành một cột và chuyển nút vào một component dùng chung.

Test dựa trên vị trí:

~~~javascript
await page.locator("div.form > div:nth-child(4) > button.primary").click();
~~~

Selector này gắn với cấu trúc DOM và class. Khi layout thay đổi, test có thể fail dù người dùng vẫn nhìn thấy và sử dụng nút đúng.

Test dựa trên hành vi:

~~~javascript
await page.getByRole("button", { name: "Gửi đăng ký" }).click();
await expect(page.getByText("Đăng ký đã được tiếp nhận")).toBeVisible();
~~~

Test thứ hai gắn với vai trò và tên người dùng nhìn thấy. Nếu nút vẫn tồn tại và hành vi không đổi, thay đổi layout không nên làm test thất bại.

Tuy nhiên, nếu yêu cầu là nút phải nằm trong một vùng cụ thể vì lý do accessibility hoặc thiết kế đã được duyệt, vị trí có thể là một phần của tiêu chí và cần test riêng.

## 8. Ví dụ: domain logic và ranh giới nội bộ

Một domain service tính phí vận chuyển. Implementation hiện tại:

1. Đọc vùng giao hàng.
2. Tìm bảng giá.
3. Tính phí theo khối lượng.
4. Áp dụng miễn phí theo hạng thành viên.

Refactor có thể chuyển các bước vào một policy object hoặc cache bảng giá. Nếu kết quả theo hợp đồng không đổi, test nghiệp vụ không nên fail chỉ vì thứ tự gọi nội bộ thay đổi.

### 8.1. Hành vi nên kiểm tra

- Vùng được hỗ trợ có mức phí đúng.
- Vùng không được hỗ trợ bị từ chối theo hợp đồng.
- Khối lượng ở biên được xử lý đúng.
- Thành viên đủ điều kiện nhận miễn phí.
- Thành viên không đủ điều kiện phải trả phí.
- Tổng phí được làm tròn đúng.

### 8.2. Chi tiết có thể kiểm tra ở unit test

Trong một unit test của policy object, có thể kiểm tra nhánh hoặc thuật toán cụ thể để xác minh logic. Điều này phù hợp khi test tập trung vào chính policy đó.

Tuy nhiên, test service cấp cao không cần xác minh policy được tạo bằng constructor nào, gọi helper nào hoặc lưu cache ra sao nếu đó không phải hợp đồng.

## 9. Khi nào chi tiết kỹ thuật trở thành yêu cầu?

Không nên áp dụng máy móc nguyên tắc “chỉ kiểm tra hành vi công khai”. Một chi tiết kỹ thuật cần được kiểm tra nếu nó ảnh hưởng trực tiếp tới yêu cầu, an toàn, khả năng tương thích hoặc rủi ro.

### 9.1. Hiệu năng và giới hạn tài nguyên

Nếu yêu cầu quy định:

- Không quá 20 truy vấn cho một thao tác.
- API phản hồi p95 dưới 300 ms ở tải xác định.
- Bộ nhớ không vượt ngưỡng trong một workload.
- Không mở quá số kết nối database được cho phép.

Thì số truy vấn, latency hoặc tài nguyên trở thành tiêu chí cần quan sát. Hãy kiểm tra tại ranh giới hoặc bằng công cụ đo phù hợp, không dựa vào số lần gọi helper tùy tiện.

### 9.2. Bảo mật

Một số thuộc tính kỹ thuật là yêu cầu bảo mật:

- Mật khẩu không được lưu dạng plaintext.
- Token phải được xác minh chữ ký.
- Dữ liệu nhạy cảm không được ghi vào log.
- Query phải chống injection.
- Secret không được xuất hiện trong response hoặc artifact.
- Quyền phải được kiểm tra phía server.

Test có thể cần quan sát cấu hình, header, log, storage hoặc cơ chế mã hóa. Đây là kiểm tra yêu cầu bảo mật, không phải phụ thuộc implementation vô cớ.

### 9.3. Giao thức và tương thích

Nếu client phụ thuộc một định dạng cụ thể, schema hoặc protocol là hợp đồng. Ví dụ:

- JSON field và enum.
- Version của event.
- Encoding và character set.
- Header idempotency.
- Signature và timestamp của webhook.
- Quy tắc retry hoặc thứ tự message.

Thay đổi không tương thích phải làm contract test fail dù giao diện nội bộ vẫn chạy.

### 9.4. Khả năng phục hồi và vận hành

Các yêu cầu về timeout, retry, circuit breaker, backpressure, durability và failover có thể đòi hỏi kiểm tra cơ chế kỹ thuật. Nên viết test dựa trên hành vi vận hành cần đạt, ví dụ “request được thử lại tối đa hai lần” hoặc “message đã commit không bị mất sau restart”, nếu đó là điều khoản đã xác nhận.

## 10. Test structure theo nhiều lớp

Không có một loại test duy nhất bảo vệ mọi claim. Có thể tổ chức test theo các lớp để mỗi test có phạm vi rõ và chi phí hợp lý.

### 10.1. Unit test

Unit test kiểm tra logic nhỏ với dependency được kiểm soát. Có thể dùng stub hoặc mock để kích hoạt nhánh.

Nên:

- Kiểm tra kết quả và quy tắc của unit.
- Dùng test double tại boundary phù hợp.
- Giữ test nhanh và cô lập.
- Tránh kiểm tra private helper của unit khác.

### 10.2. Component test

Component test kiểm tra một thành phần qua interface của nó, có thể gồm nhiều lớp nội bộ và một số dependency thật.

Nên xác định rõ component boundary, dependency nào thật, dependency nào thay thế và claim được hỗ trợ.

### 10.3. Contract test

Contract test xác minh hai bên giao tiếp tuân thủ schema và semantics đã thống nhất. Nó bảo vệ ranh giới giữa consumer và provider khi implementation bên trong thay đổi.

### 10.4. Integration test

Integration test kiểm tra tương tác thật giữa các thành phần như service với database, broker hoặc adapter. Nó phát hiện lỗi mapping, cấu hình, transaction và serialization mà unit test có thể bỏ sót.

### 10.5. End-to-end test

E2E kiểm tra luồng nghiệp vụ qua nhiều thành phần. Chọn các hành trình đại diện có rủi ro cao, tránh dùng E2E cho mọi biến thể nhỏ vì chi phí và độ khó chẩn đoán.

### 10.6. Bản đồ claim và test level

| Claim | Test level phù hợp thường gặp |
| --- | --- |
| Quy tắc tính phí trong policy | Unit |
| API trả đúng status và schema | Component/API contract |
| Consumer và provider hiểu cùng payload | Contract |
| Transaction lưu đơn và chi tiết | Integration |
| Event được broker chuyển và consumer xử lý | Messaging integration |
| Người dùng hoàn tất đặt hàng từ UI tới xác nhận | End-to-end |

Đây là gợi ý, không phải quy tắc cứng. Test level cuối cùng phụ thuộc kiến trúc, rủi ro và khả năng quan sát.

## 11. Refactoring và ý nghĩa của một test thất bại

Refactoring thay đổi cấu trúc code mà không chủ đích thay đổi hành vi công khai. Test giúp bảo vệ hành vi trong quá trình này, nhưng chỉ khi test được thiết kế ở ranh giới phù hợp.

### 11.1. Phân biệt failure có ý nghĩa và failure do coupling

Khi test fail sau refactor, hãy hỏi:

- Hợp đồng có thay đổi không?
- Kết quả hoặc side effect có thay đổi không?
- Test có dựa vào một private method hoặc cấu trúc nội bộ không?
- Assertion có kiểm tra điều khoản thật hay chỉ kiểm tra cách code hiện thực?
- Thay đổi có làm vi phạm NFR hoặc bảo mật không?

Nếu hành vi công khai đổi ngoài ý muốn, test fail là tín hiệu hữu ích. Nếu chỉ private helper được đổi tên, test fail có thể là dấu hiệu coupling không cần thiết.

### 11.2. Không sửa test một cách máy móc

Khi test fail sau refactor:

1. Đọc assertion và xác định claim.
2. So sánh kết quả thực tế với hợp đồng.
3. Kiểm tra test data và setup.
4. Xác định test đang kiểm tra behavior hay implementation detail.
5. Nếu test sai phạm vi, viết lại theo hành vi công khai.
6. Nếu hành vi thật sự thay đổi, xử lý như defect hoặc thay đổi yêu cầu.

Không cập nhật expected value chỉ để suite xanh nếu chưa có căn cứ nghiệp vụ.

### 11.3. Test nội bộ vẫn có giá trị

Một số unit test white-box có thể kiểm tra thuật toán, cấu trúc dữ liệu hoặc nhánh xử lý cụ thể. Chúng có giá trị khi mục tiêu test là chính thuật toán hoặc điều kiện kỹ thuật đó.

Tuy nhiên, cần cân nhắc chi phí bảo trì và mức độ ổn định của chi tiết. Nếu chi tiết thường xuyên thay đổi mà không ảnh hưởng yêu cầu, nên giảm coupling ở test cấp cao.

## 12. Chọn mức assertion phù hợp

Assertion nên đủ cụ thể để phát hiện lỗi nhưng không phụ thuộc những điều không thuộc hợp đồng.

### 12.1. Assertion quá rộng

~~~python
assert response is not None
~~~

Nó không phân biệt nhiều kết quả sai. Hãy kiểm tra status, dữ liệu cốt lõi và side effect cần thiết.

### 12.2. Assertion quá chặt vào implementation

~~~python
assert internal_service._cache["P-101"] == expected
~~~

Nếu cache là chi tiết nội bộ, assertion có thể fail khi đổi chiến lược cache dù caller vẫn nhận đúng giá trị. Nếu yêu cầu thực sự là cache phải có một trạng thái cụ thể, hãy ghi rõ NFR hoặc tiêu chí kỹ thuật và kiểm tra tại boundary phù hợp.

### 12.3. Assertion theo hợp đồng

~~~python
result = pricing_service.quote(order)

assert result.total == expected_total
assert result.currency == "VND"
assert result.delivery_method == "STANDARD"
~~~

Ví dụ này kiểm tra kết quả caller sử dụng. Expected phải độc lập, và nếu claim gồm persistence hoặc event, cần assertion tương ứng ở test level phù hợp.

### 12.4. Snapshot testing

Snapshot có thể hữu ích cho output phức tạp, nhưng snapshot toàn bộ object nội bộ dễ biến thành khóa cứng implementation. Hãy:

- Chỉ snapshot output công khai hoặc artifact cần so sánh.
- Loại bỏ trường biến động có lý do rõ ràng.
- Review thay đổi snapshot thay vì tự động chấp nhận.
- Không bỏ qua trường nghiệp vụ quan trọng.
- Dùng assertion cụ thể hơn cho các quy tắc có ý nghĩa.

## 13. Xây dựng test case bền vững

Một test case có thể được mô tả theo cấu trúc:

| Thành phần | Câu hỏi |
| --- | --- |
| Claim | Hành vi nào phải được bảo vệ? |
| Boundary | Caller tương tác với thành phần qua đâu? |
| Preconditions | Trạng thái và dữ liệu ban đầu là gì? |
| Action | Tác nhân thực hiện thao tác nào? |
| Observation | Kết quả được đọc từ nguồn nào? |
| Assertion | Điều kiện nào phải đúng hoặc không được xảy ra? |
| NFR | Có giới hạn hiệu năng, bảo mật hoặc vận hành nào không? |
| Evidence | Log, response, event hoặc record nào chứng minh kết quả? |

### 13.1. Ví dụ: hủy đơn trước khi giao

**Claim:** khách hàng có thể hủy đơn ở trạng thái NEW; sau khi hủy, đơn ở CANCELLED và tồn kho được giải phóng đúng một lần.

**Preconditions:** khách hàng sở hữu đơn; đơn ở NEW; đơn đang giữ một đơn vị tồn kho.

**Action:** khách hàng gửi yêu cầu hủy qua API.

**Observation và assertion:**

- API trả kết quả theo hợp đồng.
- Đơn có trạng thái CANCELLED.
- Tồn kho tăng lại đúng một đơn vị.
- Không phát event giao hàng.
- Gửi lại yêu cầu không giải phóng thêm tồn kho ngoài chính sách idempotency.

Test không cần biết hệ thống dùng một hàm cancel hay một workflow engine. Nếu thứ tự commit và phát event là một điều khoản kỹ thuật, có thể kiểm tra tại integration test.

### 13.2. Ví dụ: không cho hủy sau khi giao

**Claim:** đơn đã DELIVERED không thể chuyển về CANCELLED theo quy trình thông thường.

**Preconditions:** đơn đã giao, có lịch sử giao hàng.

**Action:** gửi yêu cầu hủy.

**Assertion:**

- Request bị từ chối theo hợp đồng.
- Trạng thái vẫn DELIVERED.
- Lịch sử giao hàng không bị xóa.
- Không hoàn tiền hoặc giải phóng tồn kho nếu không có quy trình riêng.

Các assertion tập trung vào kết quả nghiệp vụ và bất biến.

## 14. Đánh giá rủi ro khi chọn điều gì cần kiểm tra

Không thể kiểm tra mọi chi tiết ở mọi lớp. Hãy ưu tiên theo tác động của lỗi và mức phụ thuộc của caller.

Ưu tiên kiểm tra:

- Hành vi công khai mà nhiều caller phụ thuộc.
- Quy tắc tiền, quyền, dữ liệu cá nhân và trạng thái không thể đảo ngược.
- Contract giữa các nhóm hoặc dịch vụ.
- Các side effect có thể tạo dữ liệu hoặc giao dịch trùng.
- NFR đã cam kết như latency, throughput và durability.
- Các đường đi lỗi và phục hồi.

Có thể giảm kiểm tra:

- Tên private helper.
- Thứ tự nội bộ không ảnh hưởng output.
- Cấu trúc object tạm thời.
- Chi tiết framework không thuộc hợp đồng.
- Số lần gọi helper nếu không có mục tiêu hiệu năng hoặc tài nguyên.

Việc giảm kiểm tra không đồng nghĩa bỏ qua chất lượng. Hãy thay kiểm tra chi tiết nội bộ bằng assertion có ý nghĩa hơn ở ranh giới phù hợp.

## 15. Những sai lầm thường gặp

- **Nhầm public method với toàn bộ hợp đồng:** bỏ sót event, persistence hoặc side effect.
- **Kiểm tra private helper ở test cấp cao:** khiến test fail khi refactor.
- **Chỉ kiểm tra output chung chung:** không phát hiện dữ liệu hoặc trạng thái sai.
- **Dùng code coverage làm bằng chứng hành vi:** dòng code chạy qua nhưng assertion có thể yếu.
- **Mock toàn bộ dependency:** không có bằng chứng về tích hợp quan trọng.
- **Assert thứ tự nội bộ không cần thiết:** khóa chặt implementation.
- **Bỏ qua NFR:** xem latency, bảo mật hoặc durability là chi tiết dù đã có cam kết.
- **Sửa expected theo implementation mới:** vô tình chấp nhận regression.
- **Snapshot quá rộng:** mọi thay đổi cấu trúc đều tạo diff lớn khó review.
- **Không ghi boundary:** người đọc không biết test đã chạy qua phần nào của hệ thống.
- **Dùng một test cho quá nhiều claim:** failure khó chẩn đoán và kết luận không rõ.

## 16. Checklist review test structure

### Hợp đồng và ranh giới

- [ ] Claim gắn với yêu cầu hoặc rủi ro cụ thể.
- [ ] Boundary được xác định theo caller và dependency.
- [ ] Đã phân biệt hành vi công khai với chi tiết nội bộ.
- [ ] Các cam kết phi chức năng được ghi rõ nếu có.

### Assertion và observation

- [ ] Test quan sát từ nguồn phù hợp với claim.
- [ ] Assertion kiểm tra kết quả nghiệp vụ và side effect cần thiết.
- [ ] Test có cả nhánh thành công và lỗi quan trọng.
- [ ] Assertion không phụ thuộc private helper hoặc cấu trúc không ổn định nếu không có lý do.
- [ ] Expected result có oracle độc lập.

### Test level và khả năng bảo trì

- [ ] Unit, component, contract, integration và E2E được dùng đúng phạm vi.
- [ ] Dependency thật và test double được ghi rõ.
- [ ] Refactor không đổi hành vi không làm test cấp cao fail vô cớ.
- [ ] Test white-box có mục tiêu rõ về nhánh hoặc cấu trúc cần kiểm tra.
- [ ] Test hiệu năng, bảo mật hoặc giao thức bảo vệ đúng điều khoản kỹ thuật.
- [ ] Failure có thể chẩn đoán và test data có thể tái lập.

## Kết luận

Hành vi công khai là điều caller, người dùng hoặc hệ thống phụ thuộc có thể quan sát và dựa vào; chi tiết cài đặt là cách nội bộ được chọn để tạo ra hành vi đó. Test bền vững cần xuất phát từ hợp đồng, kiểm tra kết quả nghiệp vụ, trạng thái, dữ liệu và side effect có ý nghĩa, đồng thời tránh phụ thuộc vào private helper, cấu trúc hoặc thứ tự nội bộ không được cam kết. Black-box và white-box bổ sung cho nhau: một bên xác minh hành vi, bên kia hỗ trợ chọn đường đi và đánh giá mức thực thi. Khi hiệu năng, bảo mật, giao thức hoặc khả năng phục hồi đã trở thành yêu cầu, các thuộc tính kỹ thuật tương ứng phải được kiểm tra rõ ràng. Chọn đúng boundary và test level giúp suite phát hiện regression mà vẫn cho phép refactor an toàn.
