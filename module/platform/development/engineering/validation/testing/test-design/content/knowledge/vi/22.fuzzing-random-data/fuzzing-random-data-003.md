# Thiết kế corpus ban đầu từ dữ liệu hợp lệ và tình huống biên

Fuzzing dùng nhiều đầu vào khác nhau để khám phá lỗi mà bộ test cố định có thể bỏ sót. Chất lượng của quá trình này phụ thuộc đáng kể vào **corpus**: tập dữ liệu khởi đầu mà công cụ dùng trực tiếp hoặc biến đổi để tạo thêm đầu vào. Một corpus chỉ có dữ liệu ngẫu nhiên thường tạo ra nhiều đầu vào sai cấu trúc và bị từ chối sớm. Một corpus chỉ có dữ liệu hợp lệ thông thường lại có thể không chạm tới giới hạn, nhánh xử lý lỗi hoặc trạng thái ít gặp.

Corpus ban đầu nên kết hợp dữ liệu hợp lệ có ý nghĩa nghiệp vụ với các trường hợp biên được chọn có chủ đích. Dữ liệu hợp lệ giúp chương trình đi sâu vào các luồng xử lý; dữ liệu biên giúp khảo sát ngưỡng, giới hạn kích thước, cấu trúc lồng nhau và các điều kiện dễ phát sinh lỗi. Các trường hợp gần hợp lệ nhưng sai định dạng cũng có giá trị, miễn là được phân loại rõ để expected result phù hợp.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kết quả kỳ vọng và khả năng truy vết. Bài viết này hướng dẫn cách xây dựng corpus khởi đầu cho fuzzing: chọn seed, tạo biến thể biên, giữ đa dạng cấu trúc và ngữ nghĩa, quản lý chất lượng corpus và bảo đảm mỗi lỗi tìm được có thể tái lập.

## 1. Corpus và seed trong fuzzing

**Corpus** là tập đầu vào được lưu và quản lý để phục vụ một chiến dịch fuzzing. Mỗi phần tử thường được gọi là **seed**. Công cụ có thể đưa seed vào chương trình trực tiếp, hoặc dùng seed làm nền để mutation, ghép nối hay sinh đầu vào mới.

Một seed tốt không chỉ là một tệp hợp lệ. Nó nên đại diện cho một cấu trúc, một quy tắc hoặc một đường xử lý mà nhóm muốn khám phá. Ví dụ, với API tạo đơn hàng, seed có thể đại diện cho đơn một dòng hàng, đơn nhiều dòng, đơn có coupon, đơn ở đúng ngưỡng miễn phí vận chuyển hoặc đơn có tùy chọn giao hàng đặc biệt.

| Thuật ngữ | Ý nghĩa | Vai trò |
|---|---|---|
| Corpus | Tập seed được dùng trong chiến dịch | Cung cấp điểm bắt đầu và dữ liệu để công cụ biến đổi |
| Seed | Một đầu vào cụ thể trong corpus | Kích hoạt cấu trúc, nhánh hoặc hành vi nhất định |
| Mutation | Phép thay đổi seed để tạo đầu vào mới | Khám phá biến thể mà không phải tạo dữ liệu từ đầu |
| Crossover / splice | Kết hợp một phần của nhiều seed | Tạo cấu trúc hoặc tổ hợp mới khi định dạng cho phép |
| Dictionary | Tập token, từ khóa hoặc giá trị đặc biệt hỗ trợ sinh/mutation | Giúp công cụ tạo đầu vào có ý nghĩa với parser hoặc giao thức |
| Corpus minimization | Rút gọn corpus nhưng giữ mục tiêu bao phủ đã chọn | Giảm thời gian chạy và loại bỏ seed dư thừa |
| Regression corpus | Tập seed lưu lại từ lỗi đã phát hiện | Ngăn lỗi cũ tái xuất hiện |

Corpus, dictionary và bộ dữ liệu kiểm thử hồi quy có liên quan nhưng không đồng nhất. Dictionary hỗ trợ tạo đầu vào; corpus chứa các đầu vào cụ thể; regression corpus lưu các trường hợp lỗi cần chạy lại.

## 2. Xác định phạm vi trước khi chọn seed

Không nên bắt đầu bằng cách thu thập thật nhiều tệp hoặc tạo dữ liệu ngẫu nhiên ngay. Trước tiên, xác định fuzzing đang kiểm tra thành phần nào và đầu vào đi qua những bước nào.

Hãy ghi lại:

- **Target:** hàm, parser, API, bộ giải mã, bộ nhập tệp hoặc luồng nghiệp vụ được fuzz.
- **Input contract:** schema, kiểu dữ liệu, định dạng, encoding, giới hạn và trường bắt buộc.
- **Valid domain:** miền đầu vào được hỗ trợ theo hợp đồng.
- **Business constraints:** quan hệ giữa trường, quyền, trạng thái và quy tắc nghiệp vụ.
- **Observable result:** response, trạng thái, dữ liệu lưu, exception, crash, timeout hoặc side effect.
- **Test oracle:** tiêu chí xác định pass/fail, chẳng hạn không crash, từ chối đúng, giữ invariant hoặc tạo kết quả theo quy tắc.
- **Execution constraints:** môi trường, thời gian chạy, tài nguyên, reset trạng thái và cách lưu seed gây lỗi.

Phạm vi rõ giúp tránh đưa vào corpus các đầu vào không thể tới target hoặc không có cách đánh giá kết quả. Với API, cần biết fuzz ở lớp HTTP, lớp schema hay logic nghiệp vụ. Với parser, cần biết định dạng và phiên bản grammar. Với luồng có trạng thái, seed có thể cần kèm fixture và chuỗi sự kiện trước đó.

## 3. Các nhóm dữ liệu nên có trong corpus ban đầu

Một corpus khởi đầu có thể chia thành các nhóm để dễ đánh giá độ bao phủ và tìm khoảng trống.

| Nhóm seed | Nội dung | Mục đích |
|---|---|---|
| Valid baseline | Đầu vào hợp lệ, nhỏ và phổ biến | Xác nhận đường xử lý cơ bản và làm nền cho mutation |
| Valid structural variants | Các cấu trúc hợp lệ khác nhau, như trường tùy chọn, danh sách, object lồng nhau | Kích hoạt nhiều nhánh parser và logic |
| Valid business variants | Các tổ hợp hợp lệ theo quy tắc nghiệp vụ | Đi sâu vào luồng xử lý thực tế |
| Boundary-valid | Giá trị hợp lệ tại hoặc sát giới hạn | Kiểm tra xử lý đúng tại ngưỡng |
| Near-boundary invalid | Giá trị ngay ngoài giới hạn hoặc vi phạm một quy tắc | Kiểm tra validation và xử lý từ chối |
| Malformed / truncated | Cú pháp sai, thiếu trường, dữ liệu bị cắt hoặc encoding lỗi | Kiểm tra khả năng từ chối an toàn và phục hồi |
| Historical / regression | Seed từ lỗi cũ hoặc dữ liệu thực đã được khử nhạy cảm | Giữ các hành vi từng gây lỗi trong vòng lặp kiểm thử |

Không phải chiến dịch nào cũng cần mọi nhóm với tỷ lệ bằng nhau. Với parser, cấu trúc và malformed input có thể chiếm phần lớn. Với logic nghiệp vụ, valid business variants và boundary-valid thường quan trọng hơn. Với API xử lý giao dịch, cần thêm trạng thái, lịch sử và side effect.

## 4. Chọn dữ liệu hợp lệ làm nền

Dữ liệu hợp lệ giúp fuzzer vượt qua các bước kiểm tra cú pháp và schema để đi tới logic sâu hơn. Seed hợp lệ nên nhỏ, dễ hiểu, có tính đại diện và kích hoạt được hành vi quan trọng.

### 4.1. Lấy seed từ các nguồn có kiểm soát

Nguồn có thể dùng:

- Ví dụ request trong hợp đồng API hoặc tài liệu tích hợp.
- Fixture đã được dùng trong unit test, integration test hoặc acceptance test.
- Dữ liệu tổng hợp do nhóm tạo theo quy tắc nghiệp vụ.
- Bản ghi mẫu đã khử dữ liệu nhạy cảm và được phép dùng trong môi trường kiểm thử.
- Các trường hợp đã xác nhận của phân lớp tương đương, bảng quyết định hoặc chuyển trạng thái.
- Kết quả đầu vào tối thiểu được tạo từ luồng nghiệp vụ hợp lệ.

Không đưa dữ liệu sản xuất chứa thông tin cá nhân, bí mật xác thực hoặc dữ liệu nhạy cảm vào corpus nếu chưa có quy trình phê duyệt và khử dữ liệu phù hợp. Khi có thể, ưu tiên dữ liệu tổng hợp giữ cấu trúc và đặc tính cần kiểm tra.

### 4.2. Bắt đầu bằng seed nhỏ nhất có ý nghĩa

Một seed tối giản thường hữu ích hơn một bản ghi lớn chứa nhiều trường không liên quan. Ví dụ, với API tạo đơn hàng, seed cơ bản chỉ cần một khách hàng thử nghiệm, một dòng hàng hợp lệ, số lượng hợp lệ và phương thức giao hàng mặc định.

Sau đó thêm từng cấu trúc có ý nghĩa:

- Không có trường tùy chọn.
- Có từng trường tùy chọn quan trọng.
- Danh sách có một phần tử và nhiều phần tử.
- Có object lồng nhau.
- Có nhiều loại phương thức giao hàng hoặc thanh toán.
- Có ghi chú hoặc metadata theo hợp đồng.

Giữ seed nhỏ giúp mutation dễ tạo biến thể có thể hiểu và giúp thu nhỏ lỗi nhanh hơn.

### 4.3. Đại diện cho các đường xử lý khác nhau

Đừng chỉ chọn seed theo số lượng. Chọn seed để kích hoạt các nhánh hoặc chức năng khác nhau. Với một API đơn hàng, các seed có thể đại diện cho:

| Seed | Đặc điểm | Luồng cần tiếp cận |
|---|---|---|
| `order-minimal.json` | Một dòng hàng, trường tùy chọn vắng mặt | Luồng tạo đơn cơ bản |
| `order-multi-line.json` | Nhiều SKU và số lượng khác nhau | Tính tổng và lặp qua danh sách |
| `order-coupon.json` | Coupon hợp lệ và đủ điều kiện | Kiểm tra điều kiện ưu đãi |
| `order-shipping-boundary.json` | Tổng tiền đúng ngưỡng miễn phí giao hàng | Nhánh so sánh tại biên |
| `order-member.json` | Khách thành viên có quyền lợi | Quy tắc theo loại khách |
| `order-optional-fields.json` | Địa chỉ phụ, ghi chú và lựa chọn bổ sung | Xử lý trường tùy chọn |

Tên và nội dung chỉ là ví dụ. Mỗi seed thực tế nên có metadata ngắn giải thích mục đích và yêu cầu liên quan.

## 5. Thiết kế seed biên có chủ đích

Seed biên giúp fuzzer tập trung vào các vùng dễ phát sinh lỗi: giới hạn kiểu dữ liệu, độ dài, số lượng phần tử, độ sâu cấu trúc, giá trị ngưỡng và điều kiện thời gian. Nên chọn biên dựa trên hợp đồng và cách triển khai có rủi ro, không chọn các số ngẫu nhiên không có căn cứ.

### 5.1. Biên số học

Với một miền hợp lệ từ `min` đến `max`, các giá trị cần cân nhắc gồm:

- Giá trị nhỏ nhất hợp lệ.
- Giá trị lớn nhất hợp lệ.
- Giá trị liền kề bên trong miền.
- Giá trị ngay dưới `min` và ngay trên `max` nếu kiểu dữ liệu cho phép biểu diễn.
- Giá trị 0, -1, số âm hoặc số rất lớn khi có ý nghĩa với kiểu dữ liệu.
- Giá trị có phần thập phân, số âm rất nhỏ và trường hợp làm tròn nếu miền hỗ trợ.

Ví dụ với số lượng hàng từ 1 đến 100:

| Giá trị | Phân loại | Mục tiêu |
|---:|---|---|
| 0 | Ngoài miền, dưới min | Kiểm tra từ chối số lượng bằng 0 |
| 1 | Biên hợp lệ thấp | Kiểm tra số lượng tối thiểu |
| 2 | Ngay bên trong miền | Kiểm tra giá trị lân cận |
| 99 | Ngay dưới biên cao | Kiểm tra gần giới hạn |
| 100 | Biên hợp lệ cao | Kiểm tra số lượng tối đa |
| 101 | Ngoài miền, trên max | Kiểm tra từ chối vượt giới hạn |

Đối với kiểu số nguyên có giới hạn biểu diễn, cần cân nhắc giá trị sát min/max của kiểu và nguy cơ tràn số trong phép cộng, nhân hoặc chuyển kiểu. Chỉ dùng giá trị ngoài miền khi target có hợp đồng hoặc lớp kiểm tra tương ứng; ghi rõ expected result là từ chối an toàn hay xử lý theo quy tắc.

### 5.2. Biên độ dài chuỗi và kích thước dữ liệu

Nếu trường chuỗi có độ dài tối đa `L`, seed nên xét `L-1`, `L`, `L+1` cùng chuỗi rỗng nếu được phép. Với dữ liệu tệp, xem xét kích thước nhỏ nhất, sát giới hạn cấu hình và trường hợp vượt giới hạn trong môi trường kiểm thử có kiểm soát.

Các khía cạnh cần cân nhắc:

- Chuỗi rỗng, chỉ có khoảng trắng và chuỗi dài.
- Ký tự ASCII, Unicode nhiều byte, dấu kết hợp và emoji nếu định dạng hỗ trợ.
- Ký tự điều khiển hoặc ký tự không hợp lệ theo encoding.
- Dấu phân cách, escape sequence và ký tự kết thúc.
- Chuỗi lặp dài hoặc dữ liệu có entropy thấp.

Độ dài ký tự và độ dài byte không giống nhau. Nếu hợp đồng giới hạn theo byte UTF-8, cần tạo seed theo byte; nếu giới hạn theo số ký tự Unicode, phải dùng phép đếm tương ứng. Expected result cần theo đúng định nghĩa trong hợp đồng.

### 5.3. Biên số lượng phần tử và độ sâu cấu trúc

Với mảng hoặc danh sách, thử 0 phần tử, 1 phần tử, 2 phần tử, số lượng gần giới hạn và vượt giới hạn. Với cấu trúc lồng nhau, thử độ sâu tối thiểu, độ sâu thông thường, sát giới hạn và vượt giới hạn.

Ví dụ cho JSON:

- Object tối thiểu chỉ có trường bắt buộc.
- Mảng rỗng nếu được phép.
- Mảng một phần tử.
- Mảng có nhiều phần tử khác loại.
- Object lồng nhau ở độ sâu lớn nhất được hỗ trợ.
- Thiếu object con bắt buộc.
- Object con có trường thừa hoặc sai kiểu.
- Cấu trúc lồng nhau quá sâu để xác minh giới hạn parser.

Các seed quá lớn hoặc quá sâu cần giới hạn tài nguyên và timeout để tránh làm chiến dịch fuzzing mất ổn định.

### 5.4. Biên ngày giờ và thứ tự thời gian

Với ngày giờ, chọn các trường hợp quanh mốc nghiệp vụ:

- Ngay trước, đúng tại và ngay sau hạn chót.
- Ngày cuối tháng, cuối năm và năm nhuận.
- Chuyển ngày khi qua nửa đêm.
- Múi giờ khác nhau và thời điểm có thay đổi offset nếu môi trường hỗ trợ.
- `startDate = endDate`, `startDate > endDate` và khoảng thời gian bằng 0.

Không giả định mọi hệ thống dùng cùng múi giờ hoặc cùng quy tắc bao gồm thời điểm biên. Ghi rõ nguồn clock và quy tắc so sánh (`<`, `<=`, `>` hay `>=`) từ yêu cầu.

### 5.5. Biên enum, trạng thái và tổ hợp điều kiện

Seed nên đại diện cho từng giá trị enum hợp lệ, giá trị không xác định, trường vắng mặt và giá trị sai kiểu. Với trạng thái, chọn seed cho trạng thái đầu, trạng thái cuối và trạng thái trung gian; thêm chuỗi sự kiện dẫn tới trạng thái đó nếu cần.

Với nhiều điều kiện phụ thuộc, đừng sinh tất cả tổ hợp thô rồi coi chúng đều hợp lệ. Áp dụng constraint để phân biệt:

- Tổ hợp hợp lệ dùng làm seed positive.
- Tổ hợp vi phạm nghiệp vụ nhưng có thể gửi dùng làm seed negative.
- Tổ hợp không thể biểu diễn theo schema được loại khỏi corpus đầu vào thông thường, trừ khi đang fuzz parser hoặc định dạng thô để kiểm tra cách xử lý payload sai.

## 6. Kết hợp seed hợp lệ với seed gần hợp lệ

Một corpus fuzzing hiệu quả thường có cả dữ liệu hợp lệ và dữ liệu sai có chủ đích. Dữ liệu hợp lệ giúp đi sâu vào xử lý; dữ liệu sai kiểm tra validation, parser và khả năng phục hồi.

| Loại seed | Ví dụ | Kết quả kỳ vọng |
|---|---|---|
| Valid | JSON đúng schema và thỏa quy tắc nghiệp vụ | Xử lý theo chức năng |
| Boundary-valid | Số lượng đúng min/max hoặc chuỗi đúng độ dài tối đa | Chấp nhận nếu biên được quy định bao gồm |
| Near-valid invalid | Thiếu một trường bắt buộc hoặc vượt giới hạn một đơn vị | Từ chối theo hợp đồng, không crash |
| Structurally malformed | JSON lỗi dấu ngoặc, encoding không hợp lệ hoặc tệp bị cắt | Báo lỗi có kiểm soát, không làm hỏng tiến trình |
| Business-invalid | Tổ hợp có thể gửi nhưng vi phạm quy tắc | Từ chối và không tạo side effect không mong muốn |

Không trộn kết quả của các nhóm khi báo cáo. Một seed invalid bị từ chối đúng không phải là lỗi fuzzing; một seed valid bị crash là dấu hiệu nghiêm trọng hơn. Phân loại đầu vào và expected result giúp nhóm ưu tiên lỗi đúng cách.

## 7. Duy trì đa dạng của corpus

Một corpus lớn nhưng nhiều seed gần như giống nhau có thể tiêu tốn thời gian mà không mở rộng đáng kể phạm vi khám phá. Mục tiêu là duy trì các seed có giá trị khác nhau về cấu trúc, dữ liệu và hành vi.

### 7.1. Đa dạng cấu trúc

Giữ seed đại diện cho:

- Các nhánh schema khác nhau.
- Trường tùy chọn có mặt/vắng mặt.
- Kiểu dữ liệu và cấu trúc lồng nhau khác nhau.
- Danh sách rỗng, đơn phần tử và nhiều phần tử.
- Các dạng encoding hoặc định dạng được hỗ trợ.
- Các trạng thái và chuỗi sự kiện khác nhau.

### 7.2. Đa dạng ngữ nghĩa

Hai seed có cấu trúc giống nhau vẫn có thể đi qua quy tắc nghiệp vụ khác nhau. Ví dụ, hai đơn hàng cùng schema nhưng một đơn có coupon hợp lệ, một đơn có coupon hết hạn; một đơn thuộc thành viên, một đơn thuộc khách vãng lai. Hãy giữ các seed khi chúng đại diện cho lớp hoặc nhánh có ý nghĩa riêng.

### 7.3. Đa dạng theo coverage và hành vi

Nếu công cụ có coverage feedback, có thể giữ seed tạo ra đường thực thi mới hoặc khám phá trạng thái mới. Nhưng coverage không phải tiêu chí duy nhất: một seed có thể không tăng line coverage nhưng vẫn đại diện cho quy tắc nghiệp vụ, lỗi cũ hoặc giá trị biên quan trọng.

Có thể gắn metadata cho mỗi seed:

| Metadata | Ý nghĩa |
|---|---|
| `seed_id` | Định danh ổn định |
| `category` | valid, boundary, near-invalid, malformed, regression |
| `source` | Nguồn tạo hoặc fixture tham chiếu |
| `requirement_ids` | Yêu cầu hoặc quy tắc được đại diện |
| `boundary` | Trường và ngưỡng liên quan |
| `format_version` | Phiên bản schema hoặc giao thức |
| `expected_class` | Accept, reject, controlled error hoặc invariant |
| `notes` | Lý do giữ seed và giới hạn áp dụng |

## 8. Ví dụ corpus khởi đầu cho API tạo đơn hàng

Giả sử API nhận JSON với các trường `customerType`, `items`, `shippingMethod` và `couponCode`. Số lượng mỗi dòng hàng từ 1 đến 100. Thành viên được áp dụng coupon nếu thỏa điều kiện; giao hàng nhanh chỉ hỗ trợ một số khu vực. Corpus có thể bắt đầu bằng các seed sau:

| Seed ID | Nhóm | Nội dung chính | Mục tiêu |
|---|---|---|---|
| ORD-01 | Valid baseline | Khách vãng lai, một dòng hàng, giao thường | Đường tạo đơn cơ bản |
| ORD-02 | Valid structure | Thành viên, nhiều dòng hàng, không coupon | Lặp danh sách và quyền lợi thành viên |
| ORD-03 | Valid business | Thành viên, coupon hợp lệ, đủ điều kiện | Nhánh áp dụng ưu đãi |
| ORD-04 | Boundary-valid | Số lượng bằng 1 | Biên thấp hợp lệ |
| ORD-05 | Boundary-valid | Số lượng bằng 100 | Biên cao hợp lệ |
| ORD-06 | Near-invalid | Số lượng bằng 0 | Từ chối dưới min |
| ORD-07 | Near-invalid | Số lượng bằng 101 | Từ chối trên max |
| ORD-08 | Business-invalid | Khách vãng lai gửi coupon chỉ dành cho thành viên | Validation quy tắc nghiệp vụ |
| ORD-09 | Boundary-valid | Tổng đơn đúng ngưỡng áp dụng ưu đãi | So sánh tại biên |
| ORD-10 | Malformed | JSON bị thiếu dấu đóng object | Xử lý cú pháp lỗi |
| ORD-11 | Structural variant | Thiếu trường tùy chọn `couponCode` | Giá trị mặc định và xử lý trường vắng mặt |
| ORD-12 | Regression | Seed rút gọn từ lỗi đã phát hiện trước đây | Ngăn lỗi tái xuất hiện |

Các seed này chỉ là khung minh họa. Khi áp dụng, cần thay bằng schema và ngưỡng thật của API. Mỗi seed phải có expected result phù hợp; ví dụ ORD-08 cần xác định API từ chối coupon hay bỏ qua coupon theo hợp đồng, không tự giả định.

### 8.1. Ví dụ seed hợp lệ tối thiểu

```json
{
  "customerType": "GUEST",
  "items": [
    {
      "sku": "SKU-001",
      "quantity": 1
    }
  ],
  "shippingMethod": "STANDARD"
}
```

Seed này có thể dùng làm điểm bắt đầu nếu các trường và giá trị phù hợp schema thật. Sau đó tạo các biến thể riêng: thêm một dòng hàng, đổi loại khách, đổi phương thức giao hàng hoặc thêm coupon. Mỗi biến thể nên giữ các điều kiện khác ổn định nếu mục tiêu là khảo sát một yếu tố.

### 8.2. Ví dụ seed biên

Nếu `quantity` có miền từ 1 đến 100, tạo các biến thể `0`, `1`, `2`, `99`, `100` và `101`. Trong đó `1` và `100` là biên hợp lệ; `0` và `101` là trường hợp ngay ngoài miền. `2` và `99` giúp xác nhận hành vi ở sát bên trong giới hạn.

Không nên đưa tất cả các giá trị này vào một request duy nhất nếu mục tiêu là xác định phản ứng của từng biên. Tách seed để biết trường nào và giá trị nào kích hoạt lỗi.

## 9. Cấu trúc thư mục và metadata của corpus

Một cách tổ chức đơn giản là chia seed theo định dạng và nhóm mục tiêu:

```text
corpus/
  valid/
    minimal.json
    multi-line.json
    coupon-eligible.json
  boundary/
    quantity-min.json
    quantity-max.json
    threshold-exact.json
  invalid/
    quantity-zero.json
    quantity-over-max.json
    missing-required-field.json
  malformed/
    truncated-json.json
    invalid-encoding.bin
  regression/
    issue-1042.json
  manifest.yml
```

Thư mục chỉ là ví dụ; có thể dùng định dạng corpus mà công cụ fuzzing yêu cầu. Điều quan trọng là mỗi seed có thể được định danh, phân loại và liên kết tới nguồn gốc.

Manifest có thể ghi phiên bản corpus, schema, target và checksum:

```yaml
corpus_id: ORDER_API_INITIAL_01
target: order-create-api
schema_version: 2
created_from:
  - approved_api_examples
  - synthetic_business_fixtures
seed_policy:
  valid_baselines: 3
  boundary_cases: 6
  near_invalid_cases: 3
  regression_cases: 1
seeds:
  - id: ORD-01
    path: valid/minimal.json
    category: valid
    expected_class: accept
    requirement_ids:
      - REQ-ORDER-001
  - id: ORD-05
    path: boundary/quantity-max.json
    category: boundary-valid
    expected_class: accept
    requirement_ids:
      - REQ-ORDER-014
```

Các con số và ID trong manifest chỉ minh họa. Khi triển khai, số lượng seed phải phản ánh corpus thật; checksum nên được tính từ nội dung thực tế. Không ghi thông tin nhạy cảm hoặc token truy cập vào manifest.

## 10. Chuẩn bị corpus cho mutation-based fuzzing

Với mutation-based fuzzing, công cụ sửa seed để tạo đầu vào mới. Seed ban đầu cần đủ hợp lệ và đa dạng để mutation có cơ hội đi qua parser và tới các nhánh sâu.

Các dạng mutation phổ biến:

- Thay đổi giá trị số quanh ngưỡng.
- Thay chuỗi bằng chuỗi rỗng, dài, ký tự đặc biệt hoặc Unicode.
- Xóa, thêm hoặc nhân đôi trường.
- Thay kiểu dữ liệu, ví dụ số thành chuỗi hoặc null.
- Thay đổi số lượng phần tử trong mảng.
- Hoán đổi thứ tự trường hoặc phần tử khi định dạng cho phép.
- Làm hỏng một phần cú pháp hoặc cắt ngắn dữ liệu.
- Thay token bằng giá trị trong dictionary.

Mutation nên có xác suất và giới hạn phù hợp. Nếu mọi mutation đều phá cú pháp ngay lập tức, fuzzer ít khám phá được logic phía sau parser. Ngược lại, chỉ tạo biến thể hợp lệ có thể bỏ sót khả năng xử lý malformed input. Có thể tách chiến dịch theo mục tiêu: một chiến dịch ưu tiên giữ cấu trúc hợp lệ, một chiến dịch tập trung vào parser và validation.

### 10.1. Dictionary hỗ trợ mutation

Với định dạng có token đặc biệt, dictionary có thể chứa:

- Tên trường và enum hợp lệ.
- Từ khóa giao thức hoặc marker định dạng.
- Giá trị biên thường gặp như `0`, `-1`, chuỗi rỗng hoặc giá trị tối đa.
- Token nghiệp vụ như trạng thái, mã loại hoặc đơn vị.
- Dấu phân cách và chuỗi escape được định dạng hỗ trợ.

Dictionary không thay thế corpus. Token đơn lẻ có thể giúp tạo seed mới, nhưng không mang đầy đủ cấu trúc và quan hệ nghiệp vụ của một đầu vào hợp lệ.

## 11. Chuẩn bị corpus cho grammar-aware hoặc model-based fuzzing

Với JSON, XML, CSV, giao thức nhị phân hoặc ngôn ngữ có grammar, fuzzing nhận biết cấu trúc có thể giữ phần lớn cú pháp hợp lệ trong khi thay đổi giá trị và quan hệ giữa trường.

Để chuẩn bị:

1. Thu thập ví dụ hợp lệ theo schema hoặc grammar được hỗ trợ.
2. Bổ sung seed cho các nhánh cấu trúc: trường tùy chọn, mảng, object lồng nhau, enum và phiên bản.
3. Ghi constraint nghiệp vụ giữa các trường.
4. Chọn các phép mutation có thể giữ cấu trúc, ví dụ thay giá trị hoặc hoán đổi phần tử.
5. Tạo một nhóm seed malformed riêng để kiểm tra parser và validation.
6. Xác minh đầu vào sau mutation được phân loại đúng: hợp lệ, gần hợp lệ hay sai cấu trúc.

Nếu công cụ hỗ trợ grammar hoặc schema, dùng cùng phiên bản với target. Một corpus tạo theo schema cũ có thể bị từ chối sớm hoặc không kích hoạt đúng logic ở phiên bản mới.

## 12. Chọn lọc, loại trùng và thu nhỏ corpus

Sau nhiều vòng fuzzing, corpus có thể tăng nhanh. Cần giữ seed có giá trị và loại bớt phần dư thừa mà không làm mất khả năng khám phá.

### 12.1. Loại trùng

Có thể loại trùng theo checksum byte để tìm tệp giống hệt. Tuy nhiên, hai seed khác byte vẫn có thể tương đương về cấu trúc hoặc hành vi. Không nên loại chỉ dựa trên tên tệp hoặc kích thước.

### 12.2. Giữ seed có giá trị riêng

Ưu tiên giữ seed:

- Tạo coverage hoặc trạng thái mới.
- Kích hoạt nhánh validation hoặc business rule riêng.
- Đại diện cho một lớp hoặc biên quan trọng.
- Làm tái hiện lỗi hoặc regression.
- Có cấu trúc hiếm mà các seed khác chưa đại diện.

### 12.3. Corpus minimization

Thu nhỏ corpus là chọn một tập con nhỏ hơn nhưng vẫn giữ mục tiêu đã xác định, chẳng hạn coverage cấu trúc hoặc tập lỗi đã biết. Quá trình có thể:

1. Xác định mục tiêu cần giữ: coverage, nhánh, trạng thái, lỗi hoặc nhóm yêu cầu.
2. Đo đóng góp của từng seed.
3. Thử bỏ seed và chạy lại phép đo.
4. Giữ seed nếu bỏ nó làm mất mục tiêu cần bảo toàn.
5. Kiểm tra lại toàn bộ corpus rút gọn.

Không xóa regression seed chỉ vì nó không tăng coverage hiện tại. Seed đó có thể bảo vệ một lỗi cũ hoặc một điều kiện hiếm. Có thể duy trì regression corpus riêng với chính sách lưu trữ độc lập.

### 12.4. Thu nhỏ seed gây lỗi

Khi fuzzing phát hiện crash hoặc vi phạm invariant, lưu nguyên bản đầu vào trước. Sau đó thu nhỏ để tìm trường hợp tối thiểu vẫn tái hiện lỗi. Giữ lại cả seed gốc và seed rút gọn nếu cần truy vết nguồn phát hiện.

## 13. Đánh giá chất lượng corpus

Không nên chỉ đánh giá corpus bằng số lượng seed. Một corpus tốt cần cân bằng tính hợp lệ, đa dạng, khả năng tái lập và mức độ liên quan tới mục tiêu.

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Tính hợp lệ | Có seed hợp lệ để đi sâu vào logic không? |
| Độ phủ cấu trúc | Có đại diện cho trường, kiểu, nhánh schema và độ sâu khác nhau không? |
| Độ phủ nghiệp vụ | Có seed cho quy tắc, actor, trạng thái và tổ hợp quan trọng không? |
| Độ phủ biên | Có giá trị ngay dưới, tại và ngay trên ngưỡng không? |
| Đa dạng | Các seed có khác nhau về hành vi hoặc cấu trúc không? |
| Tỷ lệ bị từ chối sớm | Quá nhiều seed có bị parser/schema từ chối trước khi tới logic cần fuzz không? |
| Tái lập | Mỗi seed có nguồn, phiên bản, checksum và expected class không? |
| Khả năng thu nhỏ | Seed có đủ đơn giản để xác định nguyên nhân khi lỗi xảy ra không? |
| Khả năng bảo trì | Có chủ sở hữu, manifest và quy tắc cập nhật không? |

Tỷ lệ từ chối sớm có thể là tín hiệu để cải thiện corpus, nhưng không phải lúc nào cũng xấu: nếu target là parser hoặc validator, từ chối malformed input chính là hành vi cần kiểm tra. Hãy đánh giá theo mục tiêu chiến dịch.

## 14. Vòng phản hồi từ kết quả fuzzing

Corpus ban đầu không phải tập dữ liệu cố định mãi mãi. Sau mỗi vòng, kết quả fuzzing có thể chỉ ra seed mới, khoảng trống hoặc quy tắc chưa được mô hình hóa.

Quy trình cập nhật:

1. Thu thập seed mới có coverage, trạng thái hoặc hành vi đáng chú ý.
2. Phân loại seed: valid, boundary, invalid, malformed hoặc regression.
3. Kiểm tra seed có thực sự thêm giá trị hay trùng với corpus hiện tại.
4. Ghi requirement, schema hoặc constraint liên quan.
5. Nếu seed làm lộ lỗi, giữ bản gốc, thu nhỏ, tạo regression case và liên kết defect.
6. Cập nhật manifest và phiên bản corpus.
7. Chạy lại smoke test trên corpus mới để xác nhận không làm hỏng harness hoặc kéo dài thời gian quá mức.

Khi schema hoặc yêu cầu thay đổi, cần rà soát seed cũ. Một seed từng hợp lệ có thể trở thành invalid; một giới hạn mới có thể làm thiếu các giá trị biên. Không âm thầm sửa seed cũ mà không lưu lịch sử hoặc nguồn thay đổi.

## 15. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ dùng dữ liệu ngẫu nhiên | Nhiều đầu vào bị từ chối sớm, ít đi sâu vào logic | Bắt đầu từ seed hợp lệ và đa dạng |
| Chỉ dùng một seed hợp lệ phổ biến | Fuzzer lặp quanh một cấu trúc hẹp | Thêm biến thể cấu trúc và nghiệp vụ |
| Chọn biên không theo hợp đồng | Tạo test không có expected result rõ | Lấy min/max và toán tử so sánh từ yêu cầu |
| Gộp valid và invalid mà không phân loại | Khó đánh giá kết quả bị từ chối có đúng không | Gắn category và expected class cho từng seed |
| Chỉ tăng số lượng seed | Corpus lớn nhưng nhiều seed dư thừa | Đánh giá coverage, diversity và đóng góp |
| Loại seed chỉ vì byte khác nhau ít | Mất trường hợp đại diện cho quy tắc hoặc lỗi riêng | Dựa vào cấu trúc, coverage, ngữ nghĩa và regression value |
| Đưa dữ liệu nhạy cảm vào corpus | Rò rỉ thông tin qua artifact và log | Dùng dữ liệu tổng hợp hoặc khử nhạy cảm theo chính sách |
| Không lưu nguồn và phiên bản seed | Khó tái lập lỗi sau khi schema thay đổi | Dùng manifest, checksum và metadata |
| Xóa regression seed khi tối ưu corpus | Lỗi cũ có thể tái xuất hiện | Quản lý regression corpus riêng |
| Không cập nhật corpus khi yêu cầu đổi | Seed không còn đại diện cho miền hiện tại | Review corpus cùng mỗi thay đổi schema và rule |

## 16. Quy trình thiết kế corpus và checklist

1. **Xác định target và hợp đồng đầu vào:** schema, grammar, miền giá trị, trạng thái và oracle.
2. **Tạo seed hợp lệ tối thiểu:** dùng fixture hoặc dữ liệu tổng hợp đã xác nhận.
3. **Bổ sung biến thể cấu trúc:** trường tùy chọn, danh sách, object lồng nhau và enum.
4. **Bổ sung biến thể nghiệp vụ:** actor, quyền, trạng thái, phương thức và tổ hợp hợp lệ.
5. **Thiết kế seed biên:** min/max, sát biên, ngưỡng, độ dài, số lượng, độ sâu và thời gian.
6. **Tạo seed gần hợp lệ và malformed:** vi phạm từng điều kiện có chủ đích để kiểm tra từ chối.
7. **Phân loại và gắn metadata:** ID, nguồn, requirement, expected class, phiên bản và checksum.
8. **Đánh giá đa dạng:** kiểm tra seed có đại diện cho cấu trúc và hành vi khác nhau không.
9. **Chạy fuzzing và thu thập feedback:** giữ seed có giá trị, lưu lỗi và thu nhỏ trường hợp gây lỗi.
10. **Duy trì corpus:** loại trùng có kiểm soát, giữ regression seed và cập nhật khi schema hoặc yêu cầu thay đổi.

Trước khi bắt đầu chiến dịch, hãy kiểm tra:

- Có seed hợp lệ nhỏ để đi sâu vào logic không?
- Có đủ biến thể cấu trúc và ngữ nghĩa không?
- Các giá trị biên có dựa trên hợp đồng và quy tắc thật không?
- Đã tách boundary-valid, near-invalid và malformed chưa?
- Mỗi seed có expected class và mục đích rõ không?
- Constraint nghiệp vụ có được áp dụng khi tạo tổ hợp không?
- Có giới hạn kích thước, độ sâu, thời gian và tài nguyên không?
- Seed có nguồn gốc, phiên bản và checksum để tái lập không?
- Có cách thu nhỏ và lưu seed gây lỗi không?
- Regression corpus có được giữ khi tối ưu corpus không?

## 17. Kết luận

Corpus ban đầu nên được xây dựng từ các seed hợp lệ có ý nghĩa, các biến thể cấu trúc và nghiệp vụ, cùng những tình huống biên được chọn theo hợp đồng. Seed hợp lệ giúp fuzzer đi sâu vào logic; seed biên và seed gần hợp lệ giúp kiểm tra giới hạn, validation và khả năng xử lý lỗi. Mỗi nhóm cần được phân loại để kết quả fuzzing có thể diễn giải đúng.

Hãy ưu tiên chất lượng và tính đa dạng thay vì chỉ tăng số lượng seed. Ghi metadata, nguồn gốc và expected class; duy trì manifest; dùng feedback để giữ seed mới có giá trị; thu nhỏ và lưu lại các trường hợp gây lỗi. Một corpus được thiết kế và quản lý tốt tạo nền tảng cho chiến dịch fuzzing có mục tiêu, có thể tái lập và truy vết tới yêu cầu.
