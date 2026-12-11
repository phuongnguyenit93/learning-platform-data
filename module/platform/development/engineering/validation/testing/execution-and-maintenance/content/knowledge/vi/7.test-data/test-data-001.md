# Phân biệt dữ liệu tham chiếu, dữ liệu đầu vào và dữ liệu sinh trong test

Một test có thể thực thi đúng các bước nhưng vẫn cho kết quả sai lệch nếu nhóm không hiểu dữ liệu mà nó đang sử dụng. Một mã quốc gia trong bảng danh mục, một payload gửi tới API và một tài khoản được tạo tự động trước khi test chạy đều là dữ liệu kiểm thử, nhưng chúng có vai trò, vòng đời và cách quản lý khác nhau.

Trong vận hành kiểm thử, cần phân biệt rõ **dữ liệu tham chiếu**, **dữ liệu đầu vào** và **dữ liệu sinh**. Dữ liệu tham chiếu cung cấp các giá trị nền hoặc danh mục mà hệ thống dựa vào. Dữ liệu đầu vào là thông tin được đưa vào thao tác hoặc kịch bản cần kiểm tra. Dữ liệu sinh được tạo ra bởi fixture factory, builder, generator hoặc chính hệ thống trong quá trình thực thi. Phân loại đúng giúp chọn nguồn dữ liệu phù hợp, thiết kế assertion chính xác, cô lập test, xử lý thay đổi dữ liệu và tái lập lỗi.

Bài viết trình bày cách nhận diện ba nhóm dữ liệu, cách chúng kết hợp trong một test, và cách quản lý chúng từ lúc chuẩn bị đến khi thu thập bằng chứng và dọn dẹp sau lần chạy.

## 1. Ba nhóm dữ liệu có vai trò khác nhau

### 1.1. Dữ liệu tham chiếu

Dữ liệu tham chiếu mô tả các giá trị nền hoặc danh mục mà hệ thống dùng để diễn giải dữ liệu nghiệp vụ. Ví dụ:

- Danh sách quốc gia, tỉnh thành, đơn vị tiền tệ và mã ngôn ngữ.
- Loại tài khoản, hạng thành viên, trạng thái đơn hàng hoặc phương thức thanh toán.
- Mã sản phẩm, nhóm thuế, loại phí và quy tắc phân loại.
- Danh mục quyền, vai trò, loại hợp đồng hoặc mã lỗi chuẩn.
- Bảng quy đổi, cấu hình vùng và các giá trị tra cứu dùng chung.

Dữ liệu tham chiếu thường được nhiều test hoặc nhiều luồng nghiệp vụ dùng chung. Nó có thể thay đổi theo phiên bản sản phẩm hoặc chính sách nghiệp vụ, vì vậy không nên mặc định rằng dữ liệu tham chiếu luôn bất biến.

### 1.2. Dữ liệu đầu vào

Dữ liệu đầu vào là giá trị mà test cung cấp cho hệ thống để kích hoạt hành vi cần xác minh. Ví dụ:

- Payload gửi đến API tạo đơn hàng.
- Thông tin khách hàng nhập vào biểu mẫu.
- Số lượng, giá bán, địa chỉ giao hàng và mã giảm giá.
- Tham số truy vấn, tệp tải lên hoặc message gửi vào queue.
- Hành động của người dùng và trạng thái ban đầu cần có trước khi hành động đó diễn ra.

Dữ liệu đầu vào có thể được tạo thủ công, lấy từ fixture hoặc sinh động trong lúc chạy. Điều làm nó trở thành dữ liệu đầu vào là vai trò của nó trong test: đây là dữ liệu được đưa vào để quan sát phản ứng của hệ thống.

### 1.3. Dữ liệu sinh

Dữ liệu sinh là dữ liệu được tạo bởi một quy trình tự động thay vì được khai báo hoàn toàn dưới dạng bản ghi cố định. Có hai nhóm thường gặp:

- **Dữ liệu sinh để làm đầu vào:** được tạo bởi factory, builder, Faker, generator hoặc công cụ property-based testing. Ví dụ một khách hàng có tên, email, địa chỉ và danh sách sản phẩm được tạo theo quy tắc.
- **Dữ liệu do hệ thống sinh ra trong lúc thực thi:** ví dụ order ID, transaction ID, timestamp tạo bản ghi, mã xác nhận hoặc số thứ tự. Đây thường là dữ liệu đầu ra cần quan sát và kiểm tra.

Cần phân biệt hai nhóm này. Một test factory có thể sinh payload đầu vào, trong khi ứng dụng sinh order ID sau khi nhận payload. Cả hai đều có thể được gọi là dữ liệu sinh trong giao tiếp thông thường, nhưng chúng nằm ở hai phía khác nhau của ranh giới kiểm thử. Ghi rõ nguồn tạo và vai trò sẽ giúp assertion và báo cáo không bị nhập nhằng.

## 2. Bảng so sánh nhanh

| Tiêu chí | Dữ liệu tham chiếu | Dữ liệu đầu vào | Dữ liệu sinh |
|---|---|---|---|
| Vai trò | Cung cấp danh mục hoặc giá trị nền để diễn giải nghiệp vụ. | Kích hoạt hành vi cần kiểm tra. | Tạo dữ liệu động cho đầu vào hoặc phát sinh trong quá trình xử lý. |
| Nguồn thường gặp | Bảng danh mục, config nghiệp vụ, fixture nền. | Test case, request, form, event, fixture. | Factory, builder, generator, Faker, ứng dụng. |
| Mức chia sẻ | Thường dùng chung giữa nhiều test. | Thường thuộc một test hoặc một kịch bản. | Có thể riêng cho test, worker hoặc run. |
| Tính ổn định | Tương đối ổn định nhưng có phiên bản. | Cố định hoặc biến đổi theo mục tiêu test. | Có thể xác định hoặc ngẫu nhiên. |
| Cách xác minh | Kiểm tra mã, revision, giá trị và tính nhất quán. | Kiểm tra dữ liệu gửi đi và điều kiện tiền đề. | Kiểm tra quy tắc sinh, seed, tính hợp lệ và quan hệ dữ liệu. |
| Quản lý vòng đời | Đồng bộ theo schema/chính sách nghiệp vụ. | Setup trước test, giữ bằng chứng và cleanup nếu cần. | Tạo theo run/test, cô lập và dọn dẹp theo phạm vi. |

Một bản ghi có thể mang nhiều đặc điểm tùy ngữ cảnh. Chẳng hạn một danh sách sản phẩm cố định là dữ liệu tham chiếu khi dùng để tra cứu danh mục, nhưng có thể là dữ liệu đầu vào khi test gửi danh sách đó vào API tìm kiếm. Phân loại dựa trên vai trò trong kịch bản, không chỉ dựa vào tên bảng hoặc định dạng file.

## 3. Nhận diện dữ liệu theo vai trò trong test

Khi đọc một test case, hãy lần theo luồng dữ liệu và đặt ba câu hỏi:

1. Giá trị nào hệ thống đã có trước khi test bắt đầu và dùng để tra cứu hoặc diễn giải?
2. Test đưa giá trị nào vào hệ thống để kích hoạt hành vi?
3. Giá trị nào được tạo trong lúc chuẩn bị hoặc thực thi, và ai là thành phần tạo ra nó?

Ví dụ, test tạo đơn hàng có thể dùng:

- Dữ liệu tham chiếu: mã tiền tệ VND, nhóm thuế, loại giao hàng và trạng thái đơn hàng hợp lệ.
- Dữ liệu đầu vào: khách hàng, địa chỉ, sản phẩm, số lượng và mã khuyến mãi gửi trong request.
- Dữ liệu sinh bởi test: email duy nhất, tên khách hàng và namespace được factory tạo trước khi gửi request.
- Dữ liệu sinh bởi hệ thống: order ID, thời điểm tạo, số tiền tính toán và trạng thái đơn hàng trả về.

Việc phân biệt này giúp xác định nơi cần điều tra. Nếu mã tiền tệ không tồn tại, có thể dữ liệu tham chiếu chưa được nạp. Nếu payload có số lượng âm, có thể test đang kiểm tra validation đầu vào. Nếu order ID bị trùng, cần xem logic sinh ID hoặc cơ chế lưu trữ của sản phẩm.

### 3.1. Không nhầm dữ liệu đầu vào với kết quả mong đợi

Dữ liệu đầu vào mô tả điều test gửi vào. Kết quả mong đợi mô tả điều test dự đoán hệ thống phải làm. Hai khái niệm phải được lưu riêng.

Ví dụ:

| Thành phần | Giá trị minh họa |
|---|---|
| Dữ liệu đầu vào | Sản phẩm P-100, số lượng 2, đơn giá 100.000 VND |
| Dữ liệu tham chiếu | Thuế suất 10%, tiền tệ VND |
| Kết quả mong đợi | Tổng tiền trước thuế 200.000 VND, thuế 20.000 VND |
| Kết quả thực tế | Giá trị API trả về và bản ghi đã lưu |
| Assertion | So sánh tổng tiền và thuế thực tế với quy tắc đã định |

Không lấy chính kết quả thực tế để tạo expected value rồi so sánh với nó. Cách làm đó khiến test chỉ xác nhận hệ thống nhất quán với chính đầu ra của mình, thay vì kiểm tra hành vi theo quy tắc độc lập.

### 3.2. Xác định ranh giới dữ liệu

Một test nên xác định rõ dữ liệu được đọc, tạo, cập nhật và xóa ở đâu. Điều này đặc biệt quan trọng với hệ thống có nhiều dịch vụ:

- Test client gửi input tới API gateway.
- Dịch vụ nghiệp vụ đọc dữ liệu tham chiếu từ catalog.
- Dịch vụ lưu trữ tạo bản ghi và sinh ID.
- Worker bất đồng bộ tạo event hoặc trạng thái tiếp theo.
- Test đọc kết quả qua API hoặc truy vấn xác minh được cho phép.

Ghi nhận các ranh giới này giúp nhóm chọn đúng bằng chứng và tránh kiểm tra sai tầng. Một test API không nhất thiết cần xác minh trực tiếp mọi bảng nội bộ nếu hợp đồng API đã đủ để chứng minh hành vi.

## 4. Quản lý dữ liệu tham chiếu

Dữ liệu tham chiếu thường được chia sẻ, nên một thay đổi nhỏ có thể ảnh hưởng nhiều test. Cần quản lý nó như một phần của hợp đồng nghiệp vụ và môi trường.

### 4.1. Xác định nguồn có thẩm quyền

Với mỗi nhóm dữ liệu tham chiếu, cần biết nguồn nào là nguồn chuẩn:

- Migration hoặc seed script trong repository.
- File fixture có version.
- Service catalog hoặc API quản trị.
- Cấu hình nghiệp vụ được triển khai theo môi trường.
- Snapshot được tạo từ nguồn đã kiểm chứng.

Không duy trì cùng một danh mục ở nhiều nơi mà không có quy trình đồng bộ. Ví dụ, danh sách phương thức thanh toán trong file test có thể khác với danh mục được triển khai trong staging. Khi đó, test có thể thất bại do dữ liệu fixture lỗi thời dù sản phẩm hoạt động đúng.

### 4.2. Version hóa dữ liệu tham chiếu

Ghi nhận revision hoặc phiên bản của dữ liệu tham chiếu cùng test run. Các trường nên có:

- Reference dataset ID.
- Revision hoặc commit.
- Schema/migration revision liên quan.
- Môi trường đã nạp dữ liệu.
- Thời điểm đồng bộ hoặc seed.
- Kết quả xác minh sau nạp.

Nếu một lần chạy dùng bảng thuế revision 2026.12, nhóm cần giữ được tham chiếu đến revision đó để tái lập. Không nên chỉ ghi “staging” vì dữ liệu tham chiếu trong staging có thể thay đổi giữa hai ngày.

### 4.3. Giữ dữ liệu tham chiếu ổn định trong test

Nếu test cần xác minh một quy tắc cụ thể, hãy cố định revision hoặc tạo môi trường cô lập có danh mục xác định. Nếu test nhằm xác minh chính việc cập nhật danh mục, hãy xem thay đổi đó là một phần của kịch bản và lưu trạng thái trước/sau.

Không chỉnh sửa dữ liệu tham chiếu dùng chung giữa các test song song nếu không có cơ chế đồng bộ. Một test thay đổi trạng thái mã khuyến mãi có thể làm test khác thất bại ngoài dự kiến. Với danh mục chỉ đọc, có thể dùng fixture bất biến hoặc snapshot dùng chung.

### 4.4. Kiểm tra tính toàn vẹn và quan hệ

Dữ liệu tham chiếu cần có kiểm tra:

- Mã định danh duy nhất.
- Không có giá trị trùng ngoài chủ đích.
- Quan hệ cha/con hợp lệ.
- Mã được tham chiếu bởi input tồn tại.
- Trạng thái có hiệu lực tại thời điểm test.
- Không có bản ghi hết hạn hoặc bị vô hiệu hóa nếu kịch bản cần bản ghi hoạt động.

Ví dụ, input dùng currency code VND nhưng bảng tiền tệ chỉ có USD và EUR. Đây có thể là lỗi fixture hoặc lỗi đồng bộ catalog. Một preflight check có thể phát hiện trước khi test nghiệp vụ bắt đầu.

## 5. Thiết kế dữ liệu đầu vào theo mục tiêu kiểm thử

Dữ liệu đầu vào cần phản ánh hành vi mà test muốn xác minh. Không nên tạo một bộ dữ liệu lớn rồi dùng cho mọi test chỉ vì nó đã có sẵn.

### 5.1. Phân nhóm đầu vào

Có thể phân loại theo mục tiêu:

| Nhóm | Mục đích | Ví dụ |
|---|---|---|
| Hợp lệ thông thường | Xác minh luồng chuẩn. | Khách hàng hoạt động, địa chỉ hợp lệ, sản phẩm còn hàng. |
| Biên | Kiểm tra giới hạn. | Số lượng tối thiểu/tối đa, chuỗi ở độ dài giới hạn. |
| Không hợp lệ | Kiểm tra validation. | Email sai định dạng, số lượng âm, trường bắt buộc bị thiếu. |
| Thiếu dữ liệu | Kiểm tra trường tùy chọn hoặc bắt buộc. | Không gửi phone hoặc shipping address. |
| Tương tác quy tắc | Kiểm tra nhiều điều kiện kết hợp. | Mã giảm giá cùng thuế và phí giao hàng. |
| Trạng thái đặc biệt | Kiểm tra trạng thái nghiệp vụ. | Tài khoản bị khóa, sản phẩm ngừng bán, đơn đã hủy. |
| Khối lượng lớn | Kiểm tra giới hạn hoặc hiệu năng. | Payload nhiều item, file lớn trong giới hạn cho phép. |

Mỗi test case nên chọn dữ liệu vừa đủ để chứng minh một mục tiêu. Khi một test kiểm tra quá nhiều quy tắc cùng lúc, thất bại khó xác định dữ liệu nào gây ra vấn đề.

### 5.2. Dùng equivalence partitioning và boundary values

Thay vì liệt kê vô số giá trị, chia miền đầu vào thành các lớp có hành vi dự kiến tương đương. Sau đó chọn đại diện từ mỗi lớp và kiểm tra các biên quan trọng.

Ví dụ, hệ thống chấp nhận số lượng từ 1 đến 99:

| Lớp | Giá trị đại diện | Mục đích |
|---|---:|---|
| Dưới miền hợp lệ | 0 | Kiểm tra giá trị nhỏ hơn biên. |
| Biên dưới | 1 | Xác minh giá trị hợp lệ nhỏ nhất. |
| Bên trong miền | 25 | Xác minh trường hợp thông thường. |
| Biên trên | 99 | Xác minh giá trị hợp lệ lớn nhất. |
| Trên miền hợp lệ | 100 | Kiểm tra vượt giới hạn. |
| Sai kiểu | "many" | Kiểm tra parse/validation kiểu dữ liệu. |

Cần xác định rõ miền hợp lệ từ yêu cầu hoặc hợp đồng API. Không tự suy ra giới hạn chỉ từ dữ liệu hiện có trong môi trường.

### 5.3. Tách input khỏi test oracle

Test oracle là cơ sở độc lập để quyết định kết quả đúng. Oracle có thể là quy tắc nghiệp vụ, bảng tính chuẩn, specification hoặc giá trị tính trước bằng công thức đã review.

Ví dụ, nếu test xác minh tính phí giao hàng, expected fee nên được tính theo quy tắc độc lập hoặc fixture đã xác nhận. Không gọi lại cùng hàm tính phí sản phẩm để tạo expected value, vì lỗi trong hàm đó có thể xuất hiện ở cả actual lẫn expected và khiến test vẫn Pass.

### 5.4. Lưu input thực tế đã gửi

Khi test thất bại, lưu input thực tế đã gửi hoặc một tham chiếu có thể tái tạo nó. Với payload nhạy cảm, lưu bản đã làm sạch hoặc dữ liệu tổng hợp tương đương. Cần giữ các thông tin như:

- Test case ID và input variant.
- Fixture revision hoặc generator version.
- Giá trị đầu vào sau chuẩn hóa.
- Các reference ID được sử dụng.
- Run ID và namespace.
- Hash hoặc artifact ID của payload đã làm sạch khi phù hợp.

Điều này đặc biệt hữu ích khi test data factory tạo nhiều trường động. Người điều tra cần biết dữ liệu cuối cùng đã được gửi, không chỉ biết tên factory được gọi.

## 6. Quản lý dữ liệu sinh

Dữ liệu sinh giúp tạo nhiều trường hợp, tránh trùng lặp và kiểm tra miền đầu vào rộng. Tuy nhiên, nếu không kiểm soát, nó có thể làm test khó đọc, khó tái lập và khó điều tra.

### 6.1. Factory và builder

Factory tạo một đối tượng có giá trị mặc định hợp lệ, còn builder cho phép test thay đổi những trường cần thiết cho kịch bản.

Ví dụ minh họa:

~~~text
customer = CustomerFactory.valid()
customer.email = unique_email(run_id, test_id)
customer.status = "ACTIVE"

order_input = OrderBuilder()
    .customer(customer)
    .item(product_reference, quantity=2)
    .currency("VND")
    .build()
~~~

Factory nên tạo dữ liệu hợp lệ theo schema hiện hành. Builder nên làm rõ những trường được thay đổi cho test. Tránh factory có quá nhiều hành vi ngầm như tự gọi API, tạo quan hệ phức tạp hoặc ghi dữ liệu vào nhiều dịch vụ mà test không biết.

### 6.2. Sinh dữ liệu ngẫu nhiên

Generator có thể tạo tên, email, địa chỉ, số lượng, chuỗi, cấu trúc JSON hoặc tổ hợp dữ liệu. Cần xác định:

- Miền giá trị và ràng buộc hợp lệ.
- Seed hoặc cách tạo giá trị duy nhất.
- Generator version.
- Quy tắc tạo dữ liệu phụ thuộc nhau.
- Cách lưu input khi phát hiện lỗi.
- Khả năng thu nhỏ trường hợp lỗi nếu dùng property-based testing.

Dữ liệu ngẫu nhiên phải hợp lệ theo domain khi test luồng thành công. Nếu test validation, generator có thể tạo dữ liệu không hợp lệ theo một thuộc tính được kiểm soát. Tránh sinh một payload sai ở quá nhiều trường khiến test không thể xác định validation nào được kiểm tra.

### 6.3. Dữ liệu duy nhất và collision

Nhiều test cần email, username, mã đơn hoặc external reference duy nhất. Không dựa vào timestamp đơn giản nếu nhiều worker có thể tạo dữ liệu cùng lúc hoặc đồng hồ có độ phân giải thấp.

Có thể tạo định danh từ run ID, test ID và nonce có kiểm soát. Nếu cần tính tái lập, dùng hàm derive ổn định từ seed và test ID; nếu cần tránh va chạm trên hệ thống chia sẻ, kiểm tra uniqueness hoặc dùng cơ chế cấp ID an toàn.

Ví dụ:

~~~text
email = "qa+" + run_id + "-" + test_id + "@example.test"
external_ref = derive_reference(master_seed, test_id)
~~~

Không dùng địa chỉ email hoặc số điện thoại thật của người dùng. Dùng domain dành cho kiểm thử hoặc dữ liệu tổng hợp đã được kiểm soát.

### 6.4. Tính xác định và khả năng tái lập

Dữ liệu sinh có thể là xác định hoặc ngẫu nhiên:

- **Xác định:** cùng tham số và cùng phiên bản generator tạo cùng dữ liệu.
- **Ngẫu nhiên có seed:** cùng seed, generator và thứ tự thao tác có thể tạo cùng dữ liệu.
- **Ngẫu nhiên không lưu seed:** khó tái tạo, chỉ phù hợp với một số thử nghiệm khám phá không yêu cầu replay chính xác.

Với regression và CI, ưu tiên dữ liệu xác định hoặc random seed được lưu. Với fuzzing, có thể thay đổi seed theo run nhưng phải lưu seed và input gây lỗi.

### 6.5. Phân biệt generator với output do sản phẩm tạo

Khi test gửi một request tạo đơn, factory có thể sinh customer và item; sản phẩm sinh order ID và timestamp. Test nên xác minh output theo hợp đồng:

- ID có đúng định dạng và duy nhất theo phạm vi quy định.
- Timestamp nằm trong khoảng hợp lý và đúng timezone.
- Tổng tiền khớp quy tắc nghiệp vụ.
- Trạng thái ban đầu đúng.
- Các quan hệ tới customer và item được lưu chính xác.

Không hardcode giá trị output ngẫu nhiên của hệ thống nếu hợp đồng chỉ yêu cầu định dạng hoặc tính duy nhất. Ngược lại, nếu test cần xác minh một mã định danh cố định hoặc sequence được cấp theo quy tắc, expected value phải được định nghĩa độc lập.

## 7. Kết hợp ba nhóm dữ liệu trong một kịch bản

Một test thực tế thường sử dụng cả ba nhóm. Hãy thiết kế chúng như những lớp có quan hệ rõ ràng.

Ví dụ test tạo đơn hàng:

~~~text
Reference data
  - Currency: VND
  - Tax category: STANDARD
  - Delivery method: STANDARD
          |
          v
Input data
  - Customer details
  - Product reference
  - Quantity
  - Promotion code
          |
          v
Generated test data
  - Unique customer email
  - Run namespace
  - Correlation ID
          |
          v
Application execution
  - Validate request
  - Resolve reference data
  - Calculate total
  - Persist order
          |
          v
System-generated output
  - Order ID
  - Created timestamp
  - Calculated amount
  - Initial order status
~~~

Trình tự này giúp test biết dữ liệu nào cần chuẩn bị trước, dữ liệu nào gửi vào và dữ liệu nào cần kiểm tra sau khi hệ thống xử lý.

### 7.1. Tạo một data contract cho test

Data contract mô tả cấu trúc, kiểu, ràng buộc và quan hệ giữa các trường. Một contract tốt có thể gồm:

- Tên dữ liệu và vai trò: reference, input, generated hoặc output.
- Schema và phiên bản.
- Trường bắt buộc/tùy chọn.
- Miền giá trị và quy tắc validation.
- Khóa định danh và quan hệ.
- Nguồn dữ liệu và owner.
- Quy tắc tạo, cập nhật và xóa.
- Chính sách bảo mật và lưu giữ.

Contract giúp factory, fixture, API và test assertion dùng cùng một cách hiểu. Khi schema thay đổi, nhóm có thể xác định test và dataset nào cần cập nhật.

### 7.2. Kiểm soát quan hệ giữa các nhóm

Input thường tham chiếu tới reference data. Ví dụ, order input dùng product code và currency code. Nếu code không tồn tại, test có thể thất bại trước khi tới hành vi mục tiêu.

Dữ liệu sinh cũng có thể phụ thuộc reference data. Factory có thể chọn một product reference hợp lệ từ catalog. Cần ghi reference revision hoặc lựa chọn cụ thể để tái lập.

Output do sản phẩm tạo có thể tham chiếu input và reference. Assertion nên kiểm tra các liên kết này: order thuộc đúng customer, currency đúng với input, tax category được áp dụng đúng và tổng tiền được tính theo rule đã xác định.

## 8. Dữ liệu theo từng tầng kiểm thử

Nhu cầu dữ liệu khác nhau giữa unit, integration, API và end-to-end test. Không nên dùng cùng một chiến lược dữ liệu cho mọi tầng.

| Tầng kiểm thử | Dữ liệu phù hợp | Cách quản lý |
|---|---|---|
| Unit | Object nhỏ, fixture tối thiểu, reference stub. | Tạo trong bộ nhớ, cô lập dependency, không cần dataset lớn. |
| Component/service | Input theo contract, reference fixture, output kiểm tra được. | Seed namespace riêng hoặc mock/stub dependency có kiểm soát. |
| API/integration | Payload thực tế, reference revision tương thích, dữ liệu lưu được. | Tạo qua API/setup helper, cleanup theo run ID. |
| End-to-end | Dữ liệu nghiệp vụ xuyên nhiều dịch vụ và trạng thái liên quan. | Dataset được quản lý, account/tenant riêng, theo dõi lifecycle. |
| Performance/load | Tập dữ liệu có quy mô và phân bố đại diện. | Dataset lớn có version, warm-up, reset và kiểm soát tải. |
| Property-based/fuzz | Dữ liệu sinh theo miền và seed. | Lưu seed, input gây lỗi, generator version và quy tắc shrink. |

Unit test thường không cần copy toàn bộ reference catalog. Có thể dùng một tập fixture nhỏ để kiểm tra logic. End-to-end test cần dữ liệu tích hợp thực tế hơn, nhưng nên giới hạn số kịch bản và cô lập trạng thái để tránh phụ thuộc vào môi trường dùng chung.

## 9. Vòng đời dữ liệu trong một lần chạy

Dữ liệu cần được quản lý từ lúc chuẩn bị đến khi dọn dẹp. Một vòng đời tham khảo:

1. **Chọn:** xác định reference revision, input fixture và generator phù hợp.
2. **Tạo hoặc khôi phục:** nạp danh mục, seed dữ liệu và tạo namespace.
3. **Xác minh:** kiểm tra schema, quan hệ, số lượng và trạng thái.
4. **Gắn định danh:** liên kết dữ liệu với run ID, attempt ID và test ID.
5. **Thực thi:** sử dụng dữ liệu đúng vai trò và ghi nhận input thực tế.
6. **Thu thập:** lưu output, assertion, log và artifact cần thiết.
7. **Dọn dẹp:** xóa hoặc reset dữ liệu theo chính sách.
8. **Kiểm tra hậu cleanup:** xác nhận không còn dữ liệu hoặc tài nguyên ngoài dự kiến.

Không nên xóa dữ liệu ngay khi test kết thúc nếu cần giữ nó để điều tra. Có thể dùng trạng thái giữ lại có thời hạn cho các lần chạy thất bại, nhưng phải có owner, retention và quyền truy cập rõ ràng.

### 9.1. Setup và teardown idempotent

Setup idempotent có thể chạy lại mà không tạo ra trạng thái sai hoặc bản ghi trùng. Teardown idempotent có thể được gọi nhiều lần mà không gây lỗi dây chuyền.

Ví dụ, cleanup namespace có thể kiểm tra namespace tồn tại trước khi xóa. Seed script có thể reset đúng phạm vi dữ liệu của run ID thay vì xóa toàn bộ bảng dùng chung.

Không dùng thao tác reset toàn bộ database dùng chung khi nhiều pipeline có thể chạy đồng thời. Nếu cần môi trường sạch, tạo database hoặc schema riêng theo run hoặc dùng snapshot có quản lý.

### 9.2. Xử lý dữ liệu khi test bị timeout hoặc hủy

Khi test bị hủy giữa chừng, dữ liệu có thể ở trạng thái chưa hoàn chỉnh. Cần:

- Ghi nhận test và namespace đã tạo.
- Dùng cancellation/teardown có timeout riêng.
- Kiểm tra transaction và lock còn tồn tại.
- Đưa namespace vào danh sách cleanup nếu teardown thất bại.
- Giữ lại bằng chứng cần thiết trước khi xóa.
- Chạy cleanup job có thể retry và ghi trạng thái.

Không xem việc test runner đã thoát là bằng chứng mọi dữ liệu đã được dọn sạch.

## 10. Chạy song song mà không làm nhiễm dữ liệu

Dữ liệu là một trong những nguồn gây flaky test khi tăng mức song song. Một test có thể cập nhật trạng thái mà test khác đang đọc, hoặc hai factory tạo cùng khóa duy nhất.

### 10.1. Các kiểu nhiễm dữ liệu

- Hai test cùng sử dụng một tài khoản và thay đổi trạng thái của nó.
- Test cleanup xóa bản ghi mà test khác đang xác minh.
- Seed script reset dữ liệu dùng chung trong lúc test đang chạy.
- Factory tạo cùng email hoặc external reference.
- Test phụ thuộc thứ tự chạy để đọc dữ liệu do test trước tạo.
- Dữ liệu tham chiếu bị cập nhật giữa các test.

### 10.2. Các chiến lược cô lập

| Chiến lược | Cách hoạt động | Khi phù hợp |
|---|---|---|
| Namespace theo run | Mỗi lần chạy có vùng dữ liệu riêng. | Nhiều pipeline chạy đồng thời. |
| Namespace theo test/worker | Mỗi test hoặc worker có tập bản ghi riêng. | Test cập nhật dữ liệu và chạy song song. |
| Database/schema riêng | Tách hoàn toàn trạng thái lưu trữ. | Integration hoặc E2E có thể reset độc lập. |
| Fixture bất biến | Nhiều test cùng đọc, không ghi. | Reference data hoặc dữ liệu nền chỉ đọc. |
| Transaction rollback | Hoàn tác thay đổi sau test. | Logic chạy trong một transaction được kiểm soát. |
| Lock có thời hạn | Đồng bộ truy cập tài nguyên dùng chung. | Không thể tạo dữ liệu riêng nhưng cần thao tác tuần tự. |

Chọn mức cô lập nhỏ nhất đủ bảo vệ tính độc lập. Dùng lock cho mọi thao tác có thể làm mất lợi ích song song và tạo điểm nghẽn. Nếu dùng lock, cần timeout, lease, owner và cơ chế giải phóng khi worker dừng bất thường.

### 10.3. Phân phối reference data và generated data

Reference data chỉ đọc có thể chia sẻ nếu revision được cố định trong suốt lần chạy. Input và dữ liệu sinh nên được cô lập theo test hoặc namespace. Không để một worker thay đổi catalog dùng chung trong lúc worker khác đang đọc, trừ khi test đang kiểm tra chính hành vi cập nhật đó.

## 11. Bảo mật và quyền riêng tư của dữ liệu kiểm thử

Dữ liệu kiểm thử có thể chứa thông tin nhạy cảm nếu được sao chép từ hệ thống thật hoặc log của người dùng. Phân loại theo vai trò không thay thế yêu cầu bảo vệ dữ liệu.

### 11.1. Ưu tiên dữ liệu tổng hợp

Dùng tên, email, số điện thoại, địa chỉ và định danh giả lập. Không dùng thông tin liên hệ thật của cá nhân. Nếu cần dữ liệu có phân bố giống production, tạo dữ liệu tổng hợp theo thống kê hoặc sử dụng dữ liệu đã được ẩn danh theo quy trình được phê duyệt.

### 11.2. Kiểm soát dữ liệu sao chép và snapshot

Nếu cần dùng snapshot từ môi trường thật, cần có quy trình phê duyệt, giảm thiểu trường dữ liệu, ẩn danh, kiểm tra khả năng đảo ngược và giới hạn truy cập. Ghi nguồn, thời điểm, quy trình biến đổi và phiên bản snapshot.

Snapshot không tự động an toàn chỉ vì được dùng trong môi trường staging. Artifact, fixture, log và backup đều cần được kiểm soát.

### 11.3. Làm sạch bằng chứng

Không ghi password, token, API key, cookie, payment credential hoặc dữ liệu cá nhân không cần thiết vào test report. Với payload đầu vào, có thể lưu bản đã redaction hoặc hash và giữ dữ liệu replay trong kho có quyền truy cập giới hạn.

Khi test cần xác minh dữ liệu nhạy cảm, assertion nên kiểm tra thuộc tính được phép quan sát, ví dụ trường đã được mask hoặc quyền truy cập bị từ chối, thay vì đưa giá trị bí mật vào log.

### 11.4. Retention và cleanup

Quy định thời hạn lưu cho fixture, generated data, snapshot, input thất bại và artifact. Dữ liệu được giữ lại để điều tra cần có owner, lý do, ngày hết hạn và quyền truy cập. Sau thời hạn, xóa hoặc archive theo quy trình được kiểm soát.

## 12. Phiên bản hóa và thay đổi schema dữ liệu

Test data thường bị lỗi thời khi schema hoặc quy tắc nghiệp vụ thay đổi. Nếu không quản lý version, test có thể thất bại vì fixture không còn hợp lệ thay vì vì sản phẩm có defect.

### 12.1. Gắn revision cho dữ liệu

Mỗi fixture hoặc reference dataset nên có revision ổn định. Ghi schema revision và migration version mà nó tương thích. Với generated data, ghi generator version và schema contract.

Một manifest dữ liệu có thể như sau:

~~~yaml
test_data:
  reference:
    dataset_id: "commerce-catalog"
    revision: "2026.12.2"
    schema_revision: "catalog-v8"

  input:
    fixture_id: "checkout-valid-order"
    revision: "3"
    test_case_id: "checkout-create-001"

  generated:
    factory_version: "customer-factory-v5"
    generator_seed: 481516
    namespace: "qa-8421-checkout-create-001"

  lifecycle:
    setup_revision: "<setup-script-revision>"
    cleanup_policy: "delete-namespace"
    retention: "failure-only-7-days"
~~~

Đây là ví dụ minh họa. Cần điều chỉnh schema theo công cụ quản lý test data của dự án.

### 12.2. Cập nhật khi schema thay đổi

Khi schema thêm trường bắt buộc hoặc đổi enum:

1. Xác định reference dataset, fixture và factory bị ảnh hưởng.
2. Cập nhật data contract và generator.
3. Cập nhật test case cần dùng trường mới.
4. Kiểm tra tương thích ngược nếu nhiều phiên bản dịch vụ cùng tồn tại.
5. Chạy xác minh fixture và seed.
6. Ghi revision mới và giữ khả năng diễn giải các lần chạy cũ.

Không sửa fixture cũ tại chỗ nếu nó đang được tham chiếu bởi các lần chạy hoặc báo cáo lịch sử cần tái lập. Tạo revision mới và giữ tham chiếu đến revision trước theo chính sách lưu trữ.

### 12.3. Loại bỏ dữ liệu không còn dùng

Dữ liệu tham chiếu và fixture cũ có thể làm tăng chi phí bảo trì. Trước khi xóa, xác định test case, pipeline và report nào còn tham chiếu. Dùng mã định danh ổn định và tìm usage theo repository hoặc catalog. Xóa có kiểm soát sau khi đã thay thế hoặc xác nhận không còn nhu cầu.

## 13. Theo dõi chất lượng dữ liệu kiểm thử

Chất lượng dữ liệu ảnh hưởng trực tiếp đến độ tin cậy của test suite. Có thể theo dõi:

| Chỉ số | Ý nghĩa | Hướng cải thiện |
|---|---|---|
| Fixture validation failure | Tỷ lệ fixture không còn hợp schema. | Cập nhật contract và revision. |
| Reference mismatch | Input tham chiếu tới mã không tồn tại hoặc hết hiệu lực. | Đồng bộ catalog và xác minh trước chạy. |
| Seed setup failure | Lần khởi tạo dữ liệu không hoàn tất. | Cải thiện seed script, dependency và cleanup. |
| Duplicate data rate | Tỷ lệ trùng khóa hoặc bản ghi ngoài dự kiến. | Cô lập namespace và cải thiện unique ID. |
| Data cleanup failure | Dữ liệu tồn dư sau test. | Sửa teardown và tạo cleanup job. |
| Replay success rate | Khả năng tái tạo input gây lỗi. | Lưu input, seed, generator version và manifest. |
| Data age | Tuổi của fixture hoặc reference snapshot. | Rà soát dữ liệu lỗi thời. |
| Test data coverage | Mức bao phủ lớp dữ liệu hợp lệ, biên và không hợp lệ. | Bổ sung biến thể theo rủi ro. |

Các chỉ số cần có mẫu số, khoảng thời gian và định nghĩa thống nhất. Ví dụ, fixture validation failure nên tính trên số fixture được kiểm tra, không gộp với các lần pipeline bị hủy trước khi kiểm tra dữ liệu.

### 13.1. Kiểm tra dữ liệu trước khi test

Có thể tạo data preflight để xác minh:

- Reference dataset đúng revision.
- Fixture hợp schema.
- Các mã tham chiếu đều tồn tại.
- Namespace có thể ghi và không bị trùng.
- Tài khoản có trạng thái và quyền cần thiết.
- Seed script đã hoàn tất.
- Dữ liệu không chứa secret hoặc dữ liệu nhạy cảm ngoài chính sách.

Nếu data preflight thất bại, chặn các test phụ thuộc vào dữ liệu đó và lưu bằng chứng. Không đánh dấu toàn bộ suite Failed nếu các test chưa bắt đầu.

## 14. Ví dụ thực tế: kiểm thử tạo đơn và hoàn tiền

Giả sử nhóm kiểm tra luồng tạo đơn, thanh toán và hoàn tiền.

**Dữ liệu tham chiếu:** catalog có sản phẩm P-100 đang hoạt động, currency VND, tax category STANDARD, phương thức thanh toán SANDBOX_CARD và trạng thái đơn hàng hợp lệ. Nhóm ghi catalog revision để biết các giá trị này đến từ đâu.

**Dữ liệu đầu vào:** test gửi khách hàng, địa chỉ giao hàng, sản phẩm P-100, số lượng 2 và phương thức thanh toán. Một test khác gửi số lượng 0 để kiểm tra validation. Expected total được tính độc lập theo giá và thuế trong test oracle.

**Dữ liệu sinh:** factory tạo khách hàng có email duy nhất theo test ID, namespace riêng và correlation ID. Ứng dụng sinh order ID, transaction ID và timestamp sau khi xử lý request.

**Assertion:** test xác minh order thuộc đúng customer, currency là VND, tổng tiền đúng quy tắc, trạng thái đơn hàng ban đầu hợp lệ và transaction liên kết đúng order. Khi hoàn tiền, test kiểm tra số tiền hoàn không vượt số tiền đã thanh toán và trạng thái chuyển đúng theo hợp đồng.

**Bằng chứng:** báo cáo lưu reference revision, fixture revision, input đã làm sạch, factory version, namespace, run ID, order ID, transaction ID và trace. Nếu test thất bại, nhóm có thể xác định dữ liệu tham chiếu sai, input không hợp lệ, factory tạo dữ liệu trùng hay sản phẩm xử lý sai.

**Cleanup:** sau khi hoàn tất, namespace và dữ liệu giao dịch sandbox được dọn theo chính sách. Nếu thất bại cần điều tra, giữ artifact và dữ liệu cần thiết trong thời hạn quy định, sau đó cleanup có kiểm soát.

## 15. Những lỗi thường gặp và cách tránh

**Gọi mọi loại dữ liệu là fixture.** Cách gọi chung khiến nhóm không biết dữ liệu nào là danh mục nền, dữ liệu nào test gửi vào và dữ liệu nào được sinh khi chạy. Gắn vai trò cho từng nhóm và từng trường quan trọng.

**Dùng reference data thay đổi theo môi trường mà không ghi revision.** Cùng test có thể chạy với quy tắc khác nhau. Ghi catalog revision và xác minh trước khi thực thi.

**Dùng output thực tế để tạo expected value.** Test có thể xác nhận lỗi của chính hệ thống. Tạo oracle độc lập từ quy tắc hoặc fixture đã review.

**Factory có quá nhiều side effect.** Một lệnh tạo customer có thể âm thầm tạo account, address và subscription. Giữ factory rõ ràng, khai báo quan hệ và để test kiểm soát việc ghi dữ liệu.

**Sinh dữ liệu ngẫu nhiên nhưng không lưu input hoặc seed.** Lỗi khó replay. Lưu generator version, seed và input gây lỗi.

**Dùng chung tài khoản hoặc bản ghi giữa test song song.** Test có thể ghi đè trạng thái của nhau. Tạo namespace và dữ liệu riêng theo run/test.

**Seed chỉ thêm dữ liệu mà không reset hoặc upsert có kiểm soát.** Các lần chạy lặp tạo bản ghi trùng. Xác định chiến lược reset, upsert hoặc namespace.

**Cleanup quá rộng.** Một test xóa dữ liệu của test khác hoặc môi trường dùng chung. Giới hạn cleanup theo namespace và kiểm tra owner.

**Giữ dữ liệu lỗi vô thời hạn.** Dữ liệu và artifact có thể chứa thông tin nhạy cảm. Đặt retention, owner và quy trình xóa.

**Không cập nhật fixture khi schema đổi.** Test thất bại do dữ liệu lỗi thời và tạo cảnh báo giả. Version hóa contract, generator và fixture; cập nhật có review.

## 16. Checklist vận hành dữ liệu kiểm thử

### Trước khi thiết kế test

- [ ] Xác định dữ liệu tham chiếu cần dùng và nguồn có thẩm quyền.
- [ ] Xác định input, điều kiện tiên quyết và expected result riêng biệt.
- [ ] Xác định dữ liệu sinh từ factory/generator và output do sản phẩm tạo.
- [ ] Chọn các lớp dữ liệu thông thường, biên, không hợp lệ và trạng thái đặc biệt.
- [ ] Xác định schema, quan hệ và revision tương thích.

### Trước khi chạy

- [ ] Reference dataset đã đúng revision và được xác minh.
- [ ] Fixture hợp schema và có thể tái tạo.
- [ ] Generator có version và seed khi cần.
- [ ] Input thực tế có thể được lưu hoặc tái tạo.
- [ ] Namespace riêng đã được cấp theo run/test.
- [ ] Quyền truy cập và dữ liệu nhạy cảm phù hợp chính sách.
- [ ] Setup và cleanup có phạm vi rõ ràng.

### Trong khi chạy

- [ ] Ghi lại input thực tế và reference ID được sử dụng.
- [ ] Theo dõi dữ liệu do hệ thống sinh và quan hệ với input.
- [ ] Không để test phụ thuộc ngầm vào thứ tự hoặc dữ liệu của test khác.
- [ ] Thu thập bằng chứng có liên kết với run ID và test ID.
- [ ] Giữ dữ liệu cần thiết cho replay khi có lỗi.

### Sau khi chạy

- [ ] Assertion dùng expected value độc lập.
- [ ] Xác minh output và quan hệ dữ liệu.
- [ ] Cleanup đúng namespace và xác nhận không còn dữ liệu tồn dư.
- [ ] Lưu artifact theo retention và quyền truy cập.
- [ ] Ghi nhận fixture, reference hoặc generator cần cập nhật.
- [ ] Bổ sung regression case khi phát hiện lỗi dữ liệu hoặc quy tắc nghiệp vụ.

## Kết luận

Dữ liệu tham chiếu, dữ liệu đầu vào và dữ liệu sinh có thể xuất hiện trong cùng một test nhưng đảm nhiệm những vai trò khác nhau. Dữ liệu tham chiếu cung cấp danh mục và quy tắc nền; dữ liệu đầu vào kích hoạt hành vi; dữ liệu sinh tạo biến thể hoặc được hệ thống tạo ra trong lúc xử lý. Phân biệt rõ ba nhóm giúp nhóm biết dữ liệu đến từ đâu, cần kiểm tra điều gì và phải dọn dẹp ra sao.

Một quy trình dữ liệu kiểm thử đáng tin cậy cần nguồn có thẩm quyền, schema và revision, fixture/generator có thể tái lập, input và expected result tách biệt, namespace an toàn khi chạy song song, cùng bằng chứng gắn với từng run và test. Khi các điều kiện đó được quản lý, nhóm có thể điều tra lỗi chính xác hơn, giảm nhiễm dữ liệu giữa các test và duy trì test suite trong CI/CD qua nhiều phiên bản sản phẩm.
