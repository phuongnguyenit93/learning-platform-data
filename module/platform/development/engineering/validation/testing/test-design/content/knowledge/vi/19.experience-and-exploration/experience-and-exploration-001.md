# Error guessing từ lịch sử lỗi và hiểu biết miền nghiệp vụ

Trong **VALIDATION_TESTING_TEST_DESIGN**, các kỹ thuật như phân lớp tương đương, giá trị biên và bảng quyết định giúp chuyển quy tắc đã biết thành test case có hệ thống. Tuy vậy, đặc tả không phải lúc nào cũng mô tả hết cách hệ thống có thể hỏng. Lỗi thường xuất hiện ở những chỗ tài liệu chưa nói rõ, các tích hợp có hành vi khác nhau, dữ liệu bất thường hoặc những tình huống mà nhóm đã từng gặp ở sản phẩm tương tự.

Error guessing là kỹ thuật thiết kế kiểm thử dựa trên kinh nghiệm để dự đoán những lỗi có khả năng xuất hiện, sau đó tạo test nhằm tìm hoặc ngăn lỗi đó. Lịch sử lỗi, sự cố vận hành, phản hồi người dùng, hiểu biết miền nghiệp vụ và kiến thức kiến trúc đều có thể cung cấp manh mối. Kỹ thuật này bổ sung cho kiểm thử dựa trên đặc tả: nó giúp đặt câu hỏi ở những điểm mà yêu cầu có thể chưa đầy đủ.

Sau bài học, người học có thể:

- Giải thích error guessing và phân biệt nó với kiểm thử dựa trên đặc tả hoặc kiểm thử ngẫu nhiên.
- Khai thác lịch sử lỗi và sự cố để tìm khu vực có nguy cơ tái diễn.
- Dùng hiểu biết miền nghiệp vụ và kiến trúc để dự đoán tình huống lỗi.
- Chuyển giả thuyết lỗi thành test case có đầu vào, thao tác và expected result rõ ràng.
- Ưu tiên giả thuyết theo tác động, khả năng xảy ra và mức độ phơi nhiễm.
- Kết hợp error guessing với phân lớp, giá trị biên, bảng quyết định và mô hình trạng thái.
- Ghi lại bằng chứng, giả định, kết quả và liên kết regression để tái sử dụng.

## 1. Error guessing là gì?

Error guessing là cách người kiểm thử dùng kiến thức và kinh nghiệm để dự đoán:

- Đầu vào nào có thể khiến hệ thống xử lý sai.
- Trạng thái hoặc chuỗi sự kiện nào dễ làm lộ lỗi.
- Thành phần tích hợp nào có thể không thống nhất.
- Quy tắc nghiệp vụ nào dễ bị hiểu sai hoặc triển khai thiếu.
- Điều kiện môi trường nào có thể làm hành vi thay đổi.

Ví dụ, nếu lịch sử cho thấy hệ thống từng tính phí giao hàng sai khi đơn được sửa sau thanh toán, người kiểm thử có thể dự đoán lỗi tương tự khi thay đổi địa chỉ, số lượng hoặc phương thức giao sau khi tạo đơn. Từ giả thuyết đó, họ thiết kế test kiểm tra tổng tiền, phí, trạng thái thanh toán và bản ghi giao hàng sau mỗi lần cập nhật.

Error guessing không phải là đoán mò không có căn cứ. Một giả thuyết tốt cần chỉ ra:

1. Manh mối hoặc kinh nghiệm dẫn đến nghi ngờ.
2. Điều kiện có thể kích hoạt lỗi.
3. Hành vi sai có thể xảy ra.
4. Bằng chứng cần quan sát để xác nhận hoặc bác bỏ giả thuyết.

Kỹ thuật này thường có giá trị cao khi yêu cầu chưa mô tả đầy đủ các trường hợp lỗi, hệ thống đã có lịch sử vận hành, hoặc nhóm hiểu sâu các quy trình và dữ liệu của miền nghiệp vụ.

### Error guessing khác gì kiểm thử ngẫu nhiên?

Kiểm thử ngẫu nhiên chọn dữ liệu hoặc thao tác mà không nhất thiết có giả thuyết cụ thể. Error guessing chọn trường hợp dựa trên dấu hiệu có lý do, chẳng hạn lỗi cũ, thay đổi gần đây hoặc điểm yếu đã biết.

Ví dụ:

- Ngẫu nhiên: nhập một chuỗi bất kỳ vào trường số lượng.
- Error guessing: nhập số lượng bằng 0 vì trước đây hệ thống từng chấp nhận 0 và tạo đơn rỗng.
- Ngẫu nhiên: bấm nút thanh toán nhiều lần.
- Error guessing: gửi lại cùng yêu cầu thanh toán sau timeout vì lịch sử từng ghi nhận giao dịch bị thu tiền hai lần khi người dùng thử lại.

Ngẫu nhiên vẫn hữu ích cho khám phá dữ liệu rộng, nhưng error guessing giúp tập trung vào các rủi ro có căn cứ.

### Error guessing khác gì kiểm thử dựa trên đặc tả?

Kiểm thử dựa trên đặc tả bắt đầu từ yêu cầu, tiêu chí chấp nhận hoặc quy tắc đã công bố. Error guessing bắt đầu từ câu hỏi “ở đâu hệ thống có thể sai?” dựa trên bằng chứng và hiểu biết.

Hai cách nên bổ trợ nhau:

- Đặc tả cho biết hành vi đúng cần đạt.
- Error guessing giúp tìm trường hợp đặc biệt hoặc khoảng trống mà đặc tả chưa nói rõ.
- Khi phát hiện một giả định quan trọng, cần xác nhận với chủ sở hữu yêu cầu và cập nhật đặc tả nếu cần.

## 2. Nguồn manh mối để dự đoán lỗi

Chất lượng error guessing phụ thuộc vào chất lượng thông tin đầu vào. Không nên chỉ dựa vào trí nhớ cá nhân nếu nhóm có thể truy cập bằng chứng đã ghi nhận.

### Lịch sử lỗi và hệ thống theo dõi defect

Đây là nguồn trực tiếp nhất:

- Mô tả lỗi, bước tái hiện và dữ liệu gây lỗi.
- Phiên bản đầu tiên bị ảnh hưởng và phiên bản đã sửa.
- Nguyên nhân gốc hoặc điều kiện kích hoạt.
- Thành phần, API, bảng dữ liệu hoặc luồng liên quan.
- Test đã phát hiện lỗi và test hồi quy sau sửa.
- Lỗi tương tự đã xuất hiện ở khu vực khác hay chưa.

Không chỉ đọc tiêu đề lỗi. Phần mô tả nguyên nhân và cách sửa thường gợi ý các biến thể chưa được kiểm tra.

### Sự cố vận hành và dữ liệu sản xuất

Sự cố production có thể chỉ ra những tình huống khó tái tạo trong môi trường test:

- Timeout, độ trễ hoặc lỗi kết nối.
- Sự kiện đến lặp hoặc sai thứ tự.
- Hết tài nguyên, hàng đợi tăng hoặc tác vụ nền bị treo.
- Dữ liệu cũ không tương thích với phiên bản mới.
- Sai lệch giữa hệ thống nguồn và hệ thống nhận.
- Cấu hình khác nhau giữa môi trường.

Dùng dữ liệu đã được làm sạch hoặc tổng hợp theo chính sách bảo mật. Không đưa dữ liệu cá nhân hoặc bí mật sản xuất vào test nếu không có cơ chế được phê duyệt.

### Phản hồi người dùng và bộ phận hỗ trợ

Người dùng thường mô tả triệu chứng theo ngôn ngữ nghiệp vụ thay vì ngôn ngữ kỹ thuật:

- “Tôi đã thanh toán nhưng đơn vẫn chờ.”
- “Mã giảm giá biến mất khi quay lại giỏ hàng.”
- “Tôi thấy hai email xác nhận cho một giao dịch.”
- “Báo cáo hôm nay khác với số liệu tải xuống.”

Những mô tả này có thể gợi ý lỗi trạng thái, đồng bộ, lưu phiên, tính toán hoặc xuất dữ liệu. Cần xác minh thông tin và tái hiện có kiểm soát trước khi kết luận nguyên nhân.

### Hiểu biết miền nghiệp vụ

Người hiểu nghiệp vụ có thể dự đoán các trường hợp ít xuất hiện trong ví dụ thông thường:

- Đơn hàng được tạo sát thời điểm hết hạn khuyến mãi.
- Giao dịch hoàn tiền sau khi một phần hàng đã được giao.
- Hồ sơ doanh nghiệp thay đổi mã số thuế giữa hai kỳ đối soát.
- Người dùng có nhiều vai trò hoặc được chuyển quyền trong lúc phiên đăng nhập còn hiệu lực.
- Ngày nghỉ, múi giờ hoặc kỳ kế toán làm thay đổi cách tính hạn.

Những trường hợp này thường không phải lỗi kỹ thuật thuần túy. Chúng phát sinh khi quy tắc nghiệp vụ có ngoại lệ hoặc phụ thuộc thời gian.

### Kiến trúc và thay đổi kỹ thuật

Sơ đồ thành phần, luồng dữ liệu, hợp đồng API, lịch sử triển khai và thay đổi gần đây giúp dự đoán vùng dễ lỗi:

- Bộ chuyển đổi dữ liệu giữa hai định dạng.
- Cache hoặc bản sao dữ liệu có thể cũ.
- Hàng đợi và consumer xử lý bất đồng bộ.
- Tác vụ retry hoặc xử lý định kỳ.
- Thay đổi schema, migration hoặc enum.
- Tính toán được lặp ở nhiều dịch vụ.
- Cấu hình feature flag hoặc quyền truy cập.

Một thay đổi nhỏ ở hợp đồng dùng chung có thể ảnh hưởng nhiều consumer. Khi đó, error guessing nên mở rộng theo đường đi dữ liệu và các bên phụ thuộc.

### Lỗi từ sản phẩm hoặc miền tương tự

Kinh nghiệm từ sản phẩm khác có thể tạo giả thuyết hữu ích, chẳng hạn lỗi làm tròn tiền, xử lý ngày nhuận, upload tệp lớn hoặc callback lặp. Tuy nhiên, không được coi hành vi của sản phẩm khác là bằng chứng về hệ thống hiện tại. Hãy ghi đây là giả thuyết cần xác minh.

## 3. Đọc lịch sử lỗi để tìm mẫu tái diễn

Một lỗi riêng lẻ có thể chỉ là trường hợp đặc biệt. Nhiều lỗi cùng loại thường chỉ ra một điểm yếu có tính hệ thống.

### Phân nhóm lỗi

Có thể phân loại lịch sử lỗi theo:

- Thành phần hoặc dịch vụ.
- Quy trình nghiệp vụ.
- Loại dữ liệu và kiểu đầu vào.
- Trạng thái trước và sau lỗi.
- Thời điểm hoặc thứ tự sự kiện.
- Nguyên nhân gốc.
- Phiên bản hoặc lần thay đổi gây lỗi.
- Mức độ tác động và tần suất.

Ví dụ, một nhóm lỗi “tổng tiền không nhất quán” có thể bao gồm:

- Phí giao hàng không được cập nhật khi địa chỉ đổi.
- Mã giảm giá được áp dụng hai lần khi gửi lại yêu cầu.
- Làm tròn từng dòng khác với làm tròn tổng đơn.
- Báo cáo dùng giá trị trước thuế trong khi hóa đơn dùng giá trị sau thuế.

Nhìn theo mẫu giúp nhận ra các điểm chung như nhiều nơi cùng tính tổng, thiếu một nguồn dữ liệu chuẩn hoặc cập nhật không nguyên tử.

### Tìm nguyên nhân gốc thay vì chỉ lặp lại bước tái hiện

Khi defect đã được sửa, hãy hỏi:

1. Điều kiện nào thực sự gây lỗi?
2. Vì sao test hiện có không phát hiện?
3. Cùng nguyên nhân có thể tồn tại ở endpoint hoặc luồng khác không?
4. Dữ liệu, trạng thái hoặc thứ tự sự kiện nào chưa được thử?
5. Thay đổi sửa lỗi có thể tạo hồi quy ở nhánh lân cận nào?

Ví dụ, lỗi do so sánh ngày theo múi giờ máy chủ có thể ảnh hưởng cả thời điểm hết hạn mã ưu đãi, ngày chốt sổ và lịch giao hàng. Test hồi quy chỉ lặp lại một ngày cụ thể có thể chưa bao phủ nguyên nhân chung.

### Dấu hiệu cần mở rộng phạm vi test

- Cùng loại lỗi xuất hiện ở nhiều phiên bản.
- Cùng quy tắc được triển khai ở nhiều dịch vụ.
- Lỗi tái diễn sau khi đã sửa.
- Test phát hiện lỗi phụ thuộc dữ liệu hoặc môi trường cụ thể.
- Một thay đổi gần đây chạm vào thành phần dùng chung.
- Sự cố có tác động lớn dù xác suất xuất hiện thấp.

## 4. Dùng hiểu biết miền nghiệp vụ để hình thành giả thuyết lỗi

Hiểu biết miền giúp phát hiện những điều kiện mà tài liệu kỹ thuật có thể không nhấn mạnh.

### Thời gian và lịch

Các rủi ro thường gặp:

- Ngày bắt đầu hoặc kết thúc đúng tại ranh giới.
- Múi giờ khác nhau giữa người dùng, dịch vụ và cơ sở dữ liệu.
- Thời điểm chuyển ngày hoặc chuyển tháng.
- Ngày nhuận và tháng có số ngày khác nhau.
- Ngày nghỉ hoặc kỳ chốt sổ.
- Thời hạn được tính theo giờ, ngày lịch hay ngày làm việc.

Giả thuyết ví dụ: một mã ưu đãi hết hạn vào 00:00 theo giờ địa phương, nhưng dịch vụ kiểm tra theo UTC. Test cần xác định thời điểm ngay trước, đúng tại và ngay sau mốc hết hạn theo hợp đồng thời gian đã xác nhận.

### Tiền, số lượng và làm tròn

Các rủi ro:

- Số thập phân có nhiều chữ số hơn độ chính xác tiền tệ.
- Làm tròn từng dòng khác làm tròn tổng.
- Tỷ giá thay đổi giữa lúc báo giá và lúc thanh toán.
- Hoàn tiền một phần hoặc nhiều lần.
- Số âm, số 0 hoặc giá trị vượt giới hạn.
- Đơn vị đo hoặc đơn vị tiền tệ không nhất quán.

Giả thuyết ví dụ: tổng tiền hiển thị và số tiền gửi tới cổng thanh toán khác nhau một đơn vị nhỏ nhất do hai thành phần áp dụng quy tắc làm tròn khác nhau. Test cần dùng dữ liệu tạo ra phần lẻ ở ranh giới làm tròn và so sánh mọi giá trị liên quan.

### Vai trò và quyền

Các tình huống đáng kiểm tra:

- Người dùng có nhiều vai trò.
- Quyền vừa bị thu hồi nhưng token vẫn còn hiệu lực.
- Người dùng đổi nhóm trong lúc đang mở màn hình.
- Người dùng truy cập tài nguyên thuộc tổ chức khác.
- Quyền kế thừa hoặc quyền được ủy quyền hết hạn.

Giả thuyết ví dụ: một người dùng bị thu hồi quyền nhưng phiên cũ vẫn cho phép tải tài liệu. Test cần xác định hệ thống kiểm tra quyền tại thời điểm đăng nhập, tại mỗi yêu cầu hay theo cơ chế cache đã quy định.

### Quy trình và trạng thái

Các tình huống:

- Thao tác được gửi lặp.
- Sự kiện đến muộn hoặc sai thứ tự.
- Hai người cùng sửa một đối tượng.
- Hủy trong khi thanh toán hoặc xử lý nền đang chạy.
- Một bước thành công, bước sau thất bại.
- Trạng thái trung gian tồn tại lâu hơn dự kiến.

Giả thuyết ví dụ: người dùng bấm hủy trong lúc callback thanh toán thành công đang được xử lý. Test cần xác định trạng thái cuối, tác động tiền và cách hệ thống xử lý sự kiện đến sau.

### Dữ liệu và tích hợp

Các tình huống:

- Bản ghi tham chiếu không tồn tại hoặc đã bị vô hiệu hóa.
- Trường tùy chọn bị bỏ qua, null hoặc rỗng.
- Enum mới được gửi tới consumer cũ.
- Dữ liệu trùng hoặc không theo thứ tự.
- Một dịch vụ lưu thành công nhưng dịch vụ khác timeout.
- Dữ liệu cũ không đáp ứng schema mới.

Giả thuyết ví dụ: một trường mới được thêm vào thông điệp nhưng consumer cũ từ chối toàn bộ payload. Test cần xác minh chính sách tương thích đã công bố đối với trường không biết đến.

## 5. Từ giả thuyết lỗi đến test case

Một nghi ngờ chỉ trở thành test hữu ích khi có thể tái hiện hoặc kiểm tra bằng chứng cụ thể.

### Bước 1: Ghi manh mối

Nêu nguồn thông tin:

- Defect ID hoặc incident ID.
- Phản hồi người dùng đã được xác minh.
- Thay đổi gần đây.
- Quy tắc nghiệp vụ hoặc điểm yếu kiến trúc.
- Kinh nghiệm từ sản phẩm tương tự.

### Bước 2: Viết giả thuyết có thể bác bỏ

Dùng cấu trúc:

“Khi [điều kiện hoặc sự kiện], thành phần [X] có thể [hành vi sai], vì [nguyên nhân hoặc điểm yếu dự đoán].”

Ví dụ:

“Khi cùng một yêu cầu thu tiền được gửi lại sau timeout với cùng mã giao dịch, dịch vụ có thể ghi nhận hai khoản thu vì bước kiểm tra idempotency không được áp dụng cho callback retry.”

Giả thuyết cần cụ thể để có thể thiết kế test và xác định bằng chứng.

### Bước 3: Xác định điều kiện kích hoạt

Ghi:

- Trạng thái ban đầu.
- Dữ liệu đầu vào.
- Thời điểm hoặc thứ tự sự kiện.
- Vai trò và quyền.
- Cấu hình hoặc điều kiện môi trường.
- Phụ thuộc bên ngoài và cách mô phỏng.

### Bước 4: Xác định hành vi sai dự đoán

Ví dụ:

- Có hai khoản thu thay vì một.
- Tổng tiền không khớp.
- Trạng thái đơn chuyển sai.
- Dữ liệu bị mất khi chuyển định dạng.
- Người dùng không có quyền vẫn truy cập được.
- Hệ thống không phục hồi sau timeout.

### Bước 5: Xác định expected result và oracle

Expected result phải dựa trên yêu cầu hoặc quy tắc đã xác nhận. Oracle là bằng chứng dùng để xác định pass/fail, có thể là:

- Phản hồi API.
- Trạng thái bản ghi.
- Số lượng giao dịch.
- Sự kiện được phát.
- Nhật ký kiểm toán.
- Kết quả tính toán.
- Hành vi quan sát được qua giao diện.

Không dùng chính giả thuyết lỗi làm expected. Nếu quy tắc chưa rõ, ghi câu hỏi cần xác nhận thay vì tự đặt hành vi.

### Bước 6: Tạo biến thể lân cận

Sau test tái hiện chính, tạo các biến thể để kiểm tra phạm vi:

- Giá trị ngay dưới, đúng tại và ngay trên biên.
- Một tham số thay đổi trong khi các tham số khác giữ nguyên.
- Sự kiện gửi một lần, lặp lại và đến muộn.
- Người dùng có quyền, không có quyền và vừa bị thu hồi quyền.
- Dữ liệu mới, cũ, thiếu hoặc không đầy đủ.

### Bước 7: Đánh giá và lưu kết quả

Ghi test có phát hiện lỗi không, môi trường nào cần thiết, khả năng tái lập, bằng chứng và mối liên hệ với defect gốc. Nếu giả thuyết không tái hiện, không nhất thiết xóa nó; có thể hạ mức ưu tiên hoặc ghi rõ điều kiện chưa được tái tạo.

## 6. Ví dụ thực hành: lỗi thu tiền lặp khi retry

Giả sử lịch sử lỗi cho thấy một số yêu cầu thanh toán bị ghi nhận hai lần sau khi client timeout và gửi lại yêu cầu. Nguyên nhân được nghi ngờ là hệ thống chưa xử lý idempotency nhất quán giữa API và callback nhà cung cấp.

### Giả thuyết

Khi cùng một yêu cầu thanh toán được gửi lại với cùng idempotency key, hệ thống có thể tạo thêm giao dịch thay vì trả về kết quả của lần xử lý trước.

### Điều kiện kiểm thử

- Một đơn hàng hợp lệ đang chờ thanh toán.
- Nhà cung cấp đã xử lý lần đầu nhưng phản hồi về client bị timeout.
- Client gửi lại cùng yêu cầu và cùng idempotency key.
- Có thể quan sát số giao dịch và tổng số tiền đã thu.

### Test case

| Trường | Nội dung |
|---|---|
| Test ID | TC-EG-PAY-01 |
| Nguồn manh mối | Defect lịch sử về thu tiền trùng sau retry |
| Mục tiêu | Xác minh yêu cầu lặp không tạo tác động thu tiền thứ hai |
| Tiền điều kiện | Đơn ORD-200 đang chờ thanh toán; chưa có khoản thu trước đó |
| Dữ liệu | amount = 500.000 VND; idempotency key = KEY-ORD-200 |
| Thao tác | Gửi yêu cầu; mô phỏng timeout sau khi nhà cung cấp đã xử lý; gửi lại cùng payload và key |
| Expected | Chỉ một khoản thu thành công; lần retry trả kết quả nhất quán theo hợp đồng; tổng tiền thu không tăng lần thứ hai |
| Bằng chứng | Transaction ID, số bản ghi thu, trạng thái đơn, phản hồi retry và audit log |

### Biến thể mở rộng

- Gửi lại cùng payload và cùng key nhiều lần.
- Gửi cùng key nhưng payload khác.
- Gửi payload giống nhau nhưng key khác.
- Callback thành công đến hai lần.
- Callback thất bại đến sau callback thành công.
- Hai yêu cầu cùng key đến gần như đồng thời.

Mỗi biến thể kiểm tra một khía cạnh khác. Hành vi khi cùng key nhưng payload khác hoặc callback mâu thuẫn cần được xác định trong hợp đồng thanh toán. Không tự suy đoán cách xử lý.

## 7. Ví dụ thực hành: lỗi hết hạn ưu đãi theo múi giờ

Giả sử lịch sử hỗ trợ ghi nhận mã ưu đãi đôi khi được chấp nhận sau thời điểm hết hạn. Nhóm nghi ngờ giao diện hiển thị giờ địa phương nhưng dịch vụ kiểm tra theo UTC mà không chuyển đổi đúng.

### Giả thuyết

Một mã ưu đãi có thể được áp dụng sau hạn vì thời điểm hết hạn được so sánh theo múi giờ khác với múi giờ được quy định trong chính sách.

### Cần xác nhận trước khi test

- Hạn hết hiệu lực được lưu theo UTC hay giờ địa phương?
- Mốc hết hạn có bao gồm thời điểm bằng chính xác không?
- Chính sách dùng thời điểm hay ngày lịch?
- Múi giờ nào được áp dụng cho người dùng và thị trường?

Nếu chưa rõ các điểm này, chưa thể chốt expected ở đúng biên.

### Test case minh họa

| Test ID | Thời điểm so với hạn | Expected theo giả định hết hạn tại thời điểm T và T không còn hiệu lực |
|---|---|---|
| TC-EG-EXP-01 | T trừ 1 giây | Chấp nhận nếu các điều kiện khác hợp lệ |
| TC-EG-EXP-02 | Đúng T | Từ chối |
| TC-EG-EXP-03 | T cộng 1 giây | Từ chối |
| TC-EG-EXP-04 | Cùng thời điểm UTC nhưng hiển thị ở múi giờ khác | Kết quả nhất quán theo cùng một instant |
| TC-EG-EXP-05 | Thời điểm sát chuyển ngày địa phương | Áp dụng đúng chính sách ngày và múi giờ đã xác nhận |

Test này kết hợp error guessing từ lịch sử lỗi với kiểm thử giá trị biên. Lịch sử giúp chọn vùng rủi ro; giá trị biên giúp xác định các điểm cụ thể cần thử.

## 8. Ví dụ thực hành: lỗi quyền sau khi thay đổi vai trò

Giả sử một incident cho thấy người dùng vẫn xem được báo cáo sau khi quyền đã bị thu hồi. Nhóm nghi ngờ cache quyền hoặc token cũ chưa được cập nhật.

### Giả thuyết

Sau khi quyền xem báo cáo bị thu hồi, một phiên đang hoạt động có thể tiếp tục truy cập báo cáo do hệ thống chỉ kiểm tra quyền lúc đăng nhập.

### Thiết kế test

1. Tạo người dùng có quyền xem báo cáo.
2. Đăng nhập và xác nhận truy cập thành công.
3. Thu hồi quyền bằng quy trình quản trị.
4. Dùng phiên hiện tại gửi lại yêu cầu xem báo cáo.
5. Đăng nhập phiên mới và thử lại.
6. Kiểm tra audit log và dữ liệu trả về.

Expected cần theo chính sách:

- Nếu quyền phải có hiệu lực ngay, phiên hiện tại phải bị từ chối sau khi thu hồi.
- Nếu có độ trễ cache được chấp nhận, hệ thống phải tuân thủ thời hạn hiệu lực đã quy định.
- Phiên mới phải phản ánh quyền hiện tại.
- Không trả nội dung báo cáo sau khi quyền không còn hiệu lực theo chính sách.

Không tự đặt thời hạn thu hồi quyền. Nếu yêu cầu không quy định thời gian hiệu lực, cần làm rõ trước khi đánh giá.

## 9. Ưu tiên giả thuyết theo rủi ro

Không phải mọi ý tưởng error guessing đều cần trở thành test ngay. Số lượng giả thuyết có thể lớn, vì vậy cần chọn theo rủi ro và bằng chứng.

Có thể đánh giá từng giả thuyết theo ba khía cạnh:

- **Tác động:** mức độ thiệt hại nếu lỗi xảy ra, như mất tiền, lộ dữ liệu, sai trạng thái hoặc gián đoạn dịch vụ.
- **Khả năng xảy ra:** tần suất hoặc bằng chứng lỗi đã xuất hiện, độ phức tạp và số lần thay đổi liên quan.
- **Mức phơi nhiễm:** số người dùng, giao dịch, dịch vụ hoặc luồng bị ảnh hưởng.

Có thể dùng thang thấp/trung bình/cao cho từng khía cạnh. Điểm số chỉ hỗ trợ sắp xếp, không phải xác suất thống kê chính xác.

| Giả thuyết | Tác động | Khả năng xảy ra | Phơi nhiễm | Ưu tiên gợi ý |
|---|---|---|---|---|
| Thu tiền trùng khi retry | Cao | Đã có lỗi lịch sử | Nhiều giao dịch | Rất cao |
| Quyền cũ còn hiệu lực sau thu hồi | Cao | Có incident | Người dùng có phân quyền | Rất cao |
| Nhãn giao diện sai khi trường tùy chọn rỗng | Thấp | Có thể xảy ra | Một màn hình | Thấp đến trung bình |
| Hết hạn ưu đãi sai múi giờ | Trung bình đến cao | Có phản hồi lặp | Thị trường nhiều múi giờ | Cao |

Khi ưu tiên, cũng xem xét:

- Lỗi có thể tái diễn sau thay đổi gần đây không?
- Có test tự động hiện tại bao phủ chưa?
- Có cách quan sát kết quả đáng tin cậy không?
- Chi phí tái hiện và chuẩn bị môi trường là bao nhiêu?
- Rủi ro có thể được kiểm tra sớm ở cấp API hoặc thành phần không?

Nếu lỗi có hậu quả nghiêm trọng, không nên hạ ưu tiên chỉ vì xác suất thấp hoặc khó tái hiện.

## 10. Kết hợp error guessing với kỹ thuật thiết kế test khác

Error guessing tạo ra giả thuyết và điểm nghi ngờ. Các kỹ thuật khác giúp biến giả thuyết thành tập test có cấu trúc.

### Với phân lớp tương đương

Nếu lịch sử lỗi cho thấy chuỗi chỉ có khoảng trắng gây lỗi, tách lớp chuỗi rỗng, khoảng trắng, chuỗi hợp lệ và chuỗi sai định dạng. Chọn đại diện cho từng lớp theo hành vi dự kiến.

### Với giá trị biên

Nếu lỗi từng xuất hiện ở ngưỡng số lượng hoặc thời hạn, kiểm tra ngay dưới, đúng tại và ngay trên biên. Với biên kết hợp, giữ các biến còn lại hợp lệ để cô lập ràng buộc.

### Với bảng quyết định

Nếu lỗi xuất hiện khi nhiều điều kiện cùng đúng, lập bảng quyết định để kiểm tra tổ hợp. Ví dụ, mã ưu đãi hợp lệ nhưng sản phẩm bị loại trừ, hoặc người dùng có quyền nhưng giao dịch đã quá hạn.

### Với mô hình trạng thái

Nếu lỗi phụ thuộc thứ tự sự kiện, mô hình hóa trạng thái ban đầu, sự kiện, guard và trạng thái đích. Thử sự kiện lặp, đến muộn, bị hủy hoặc đến sai thứ tự theo chính sách.

### Với kiểm thử tổ hợp có ràng buộc

Nếu lỗi phụ thuộc nhiều tham số, dùng constrained pairwise để bao phủ cặp giá trị hợp lệ, sau đó thêm tổ hợp rủi ro cao và test âm vi phạm constraint.

### Với kiểm thử thăm dò

Error guessing có thể dẫn tới một phiên exploratory testing. Người kiểm thử dùng giả thuyết để định hướng thao tác, quan sát hành vi và cập nhật câu hỏi. Khi phát hiện lỗi hoặc một đường đi có giá trị, chuyển kết quả thành test case có thể tái lập và regression.

## 11. Dùng phiên kiểm thử thăm dò để phát triển giả thuyết

Trong một số tình huống, chưa thể viết test case đầy đủ ngay vì cần tìm hiểu hành vi trước. Có thể tổ chức một phiên khám phá có mục tiêu:

- **Mục tiêu:** khu vực hoặc rủi ro muốn tìm hiểu.
- **Manh mối:** lỗi cũ, thay đổi gần đây hoặc hiểu biết nghiệp vụ.
- **Giả thuyết:** hành vi sai có thể xảy ra.
- **Dữ liệu và môi trường:** tài khoản, trạng thái, cấu hình và dữ liệu cần chuẩn bị.
- **Thời lượng hoặc giới hạn:** phạm vi phiên khám phá.
- **Quan sát:** phản hồi, log, trạng thái và dữ liệu.
- **Kết quả:** lỗi tìm thấy, giả thuyết bị bác bỏ hoặc câu hỏi mới.

Ví dụ charter:

~~~text
Mục tiêu:
Tìm lỗi đồng bộ tổng tiền khi giỏ hàng thay đổi sau khi áp dụng mã ưu đãi.

Manh mối:
Lịch sử từng ghi nhận phí và giảm giá không được tính lại sau khi sửa giỏ.

Giả thuyết:
Thêm/xóa sản phẩm có thể làm tổng tiền, phí và mức giảm không nhất quán.

Thao tác khám phá:
- Áp dụng mã ưu đãi.
- Thêm sản phẩm đủ điều kiện và không đủ điều kiện.
- Xóa sản phẩm.
- Thay đổi số lượng.
- Tải lại trang hoặc mở giỏ ở phiên khác.

Bằng chứng:
Subtotal, discount, shipping fee, total, trạng thái mã và bản ghi đơn.
~~~

Phiên khám phá không thay thế việc ghi test hồi quy. Khi phát hiện hành vi sai, lưu dữ liệu, bước tái hiện và expected result theo quy tắc đã xác nhận.

## 12. Quản lý giả thuyết và truy vết

Một danh sách giả thuyết giúp nhóm không phụ thuộc vào trí nhớ và có thể đánh giá lại khi hệ thống thay đổi.

### Mẫu ghi nhận giả thuyết

| Trường | Nội dung |
|---|---|
| Hypothesis ID | Mã giả thuyết |
| Nguồn manh mối | Defect, incident, phản hồi, thay đổi hoặc kiến thức miền |
| Khu vực | Thành phần, API, quy trình hoặc dữ liệu |
| Giả thuyết lỗi | Điều kiện và hành vi sai dự đoán |
| Nguyên nhân nghi ngờ | Điểm yếu có thể dẫn tới lỗi |
| Mức tin cậy | Thấp, trung bình hoặc cao, kèm lý do |
| Tác động | Hậu quả nếu giả thuyết đúng |
| Test ID | Test xác minh giả thuyết |
| Kết quả | Đã tái hiện, không tái hiện, cần thêm bằng chứng |
| Defect ID | Lỗi được tạo nếu phát hiện |
| Regression ID | Test hồi quy sau sửa |

### Mẫu test case

~~~text
Test ID:
Tên:
Hypothesis ID:
Nguồn manh mối:
Requirement / Rule / Risk ID:

Giả thuyết:
Điều kiện kích hoạt:
- Trạng thái ban đầu:
- Dữ liệu:
- Vai trò:
- Thời điểm/thứ tự sự kiện:
- Cấu hình/phụ thuộc:

Thao tác:
1.
2.

Hành vi sai dự đoán:
Expected result:
- Kết quả nghiệp vụ:
- Trạng thái:
- Dữ liệu:
- Tác động không được xảy ra:

Oracle/bằng chứng:
Kết quả thực tế:
Khả năng tái lập:
Defect ID:
Regression ID:
~~~

### Liên kết từ lỗi tới regression

Khi lỗi được xác nhận:

1. Ghi defect và nguyên nhân gốc.
2. Lưu test tái hiện với dữ liệu ổn định.
3. Thêm test hồi quy ở cấp phù hợp.
4. Xem xét các thành phần và luồng dùng chung nguyên nhân.
5. Cập nhật giả thuyết liên quan và ma trận truy vết.

Một test hồi quy tốt không chỉ lặp lại thao tác từng gây lỗi. Nó cần kiểm tra điều kiện cốt lõi và bảo vệ các biến thể gần kề có cùng nguyên nhân.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Dựa hoàn toàn vào trí nhớ | Bỏ sót lỗi cũ và lặp lại ý tưởng | Tra cứu defect, incident và phản hồi đã xác minh |
| Đoán không có manh mối | Tạo nhiều test ít giá trị | Ghi nguồn và lý do cho từng giả thuyết |
| Chỉ lặp lại bước tái hiện lỗi cũ | Bỏ sót biến thể cùng nguyên nhân | Phân tích nguyên nhân gốc và mở rộng vùng ảnh hưởng |
| Xem giả thuyết là sự thật | Đặt expected sai | Xác nhận quy tắc và dùng oracle độc lập |
| Chỉ tập trung vào lỗi kỹ thuật | Bỏ qua ngoại lệ miền nghiệp vụ | Hỏi chuyên gia nghiệp vụ về lịch, vai trò và trường hợp hiếm |
| Không ưu tiên giả thuyết | Dàn trải thời gian vào rủi ro thấp | Xếp hạng theo tác động, khả năng và phơi nhiễm |
| Không lưu điều kiện môi trường | Không tái lập được kết quả | Ghi phiên bản, cấu hình, dữ liệu và phụ thuộc |
| Gộp nhiều giả thuyết vào một test | Khó xác định nguyên nhân khi thất bại | Tách test theo giả thuyết hoặc điều kiện chính |
| Chỉ kiểm tra phản hồi giao diện | Bỏ sót dữ liệu hoặc tác động phía sau | Quan sát trạng thái, bản ghi và sự kiện liên quan |
| Không biến lỗi đã sửa thành regression | Lỗi có thể tái diễn | Gắn Defect ID với Regression ID |
| Dùng dữ liệu production không kiểm soát | Rủi ro lộ thông tin và khó tái lập | Dùng dữ liệu giả lập hoặc dữ liệu đã làm sạch theo chính sách |

## 14. Checklist trước khi hoàn tất error guessing

- [ ] Giả thuyết có nguồn manh mối rõ ràng.
- [ ] Khu vực hoặc thành phần có nguy cơ được xác định.
- [ ] Điều kiện kích hoạt và hành vi sai dự đoán có thể kiểm tra.
- [ ] Expected result dựa trên yêu cầu hoặc quy tắc đã xác nhận.
- [ ] Oracle và bằng chứng pass/fail được xác định trước.
- [ ] Các biến thể lân cận và giá trị biên quan trọng được xem xét.
- [ ] Giả thuyết được ưu tiên theo tác động, khả năng và mức phơi nhiễm.
- [ ] Test âm được tách khỏi test luồng hợp lệ khi phù hợp.
- [ ] Dữ liệu, trạng thái, cấu hình và phiên bản có thể tái lập.
- [ ] Không dùng dữ liệu nhạy cảm ngoài chính sách.
- [ ] Kết quả không tái hiện được ghi lại thay vì bị quên.
- [ ] Lỗi được phát hiện liên kết với defect và test hồi quy.
- [ ] Các thành phần khác có cùng nguyên nhân gốc đã được xem xét.

## Kết luận

Error guessing dùng lịch sử lỗi, sự cố, phản hồi và hiểu biết miền nghiệp vụ để dự đoán nơi hệ thống có thể hỏng. Giá trị của kỹ thuật nằm ở giả thuyết có căn cứ, điều kiện kích hoạt rõ và expected result có thể kiểm chứng. Khi kết hợp với phân lớp, giá trị biên, bảng quyết định, mô hình trạng thái và kiểm thử thăm dò, nhóm có thể biến kinh nghiệm thành test case tái lập, ưu tiên đúng rủi ro và duy trì regression theo nguyên nhân gốc.
