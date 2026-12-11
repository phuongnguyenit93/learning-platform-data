# Chạy kiểm tra lân cận để phát hiện tác dụng phụ

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, sau khi sửa một defect hoặc thay đổi một thành phần, nhóm cần xác minh cả hành vi trực tiếp lẫn những khu vực có thể bị ảnh hưởng gián tiếp. Một unit test của hàm vừa sửa có thể pass nhưng thay đổi vẫn làm hỏng caller, API consumer, dữ liệu dùng chung, luồng nghiệp vụ hoặc cấu hình triển khai. Vì vậy, ngoài test nhắm đúng phần thay đổi, cần chạy **kiểm tra lân cận (neighboring tests)** để phát hiện tác dụng phụ trước khi hoàn tất xác nhận và hồi quy.

Kiểm tra lân cận là tập test được chọn dựa trên mối quan hệ phụ thuộc với thành phần thay đổi. “Lân cận” không chỉ là file nằm cạnh trong thư mục hoặc test có tên giống nhau. Một test ở module khác vẫn có thể rất gần về mặt hành vi nếu nó gọi cùng API, dùng chung schema, tiêu thụ cùng event hoặc dựa vào cùng một quy tắc nghiệp vụ.

Mục tiêu là mở rộng phạm vi kiểm tra có căn cứ: đủ rộng để phát hiện ảnh hưởng lan truyền, đủ tập trung để phản hồi nhanh và đủ minh bạch để người khác hiểu vì sao từng test được chọn.

## 1. Vì sao test trực tiếp chưa đủ?

Một thay đổi thường đi qua nhiều lớp. Ví dụ, sửa cách làm tròn thuế trong một hàm dùng chung có thể ảnh hưởng đến checkout, hóa đơn, hoàn tiền, báo cáo doanh thu và API đối tác. Unit test của hàm tính thuế chỉ xác minh đầu ra ở một phạm vi hẹp; nó không chứng minh mọi caller xử lý kết quả mới đúng.

Tác dụng phụ có thể xuất hiện ở các dạng:

- **Ảnh hưởng caller:** thay đổi kiểu dữ liệu, giá trị trả về, exception hoặc thứ tự gọi làm thành phần sử dụng bị lỗi.
- **Ảnh hưởng contract:** API, event, schema hoặc file format thay đổi khiến consumer không còn tương thích.
- **Ảnh hưởng dữ liệu:** migration, constraint, default hoặc cách ghi dữ liệu làm hỏng truy vấn, báo cáo hay dữ liệu cũ.
- **Ảnh hưởng trạng thái:** cache, session, transaction, fixture hoặc global state bị thay đổi ngoài dự kiến.
- **Ảnh hưởng luồng nghiệp vụ:** một bước dùng chung làm thay đổi điều kiện hoặc thứ tự của quy trình khác.
- **Ảnh hưởng môi trường:** cấu hình, quyền, feature flag, runtime hoặc dependency làm hành vi khác đi ở một nền tảng.
- **Ảnh hưởng vận hành:** tải, số kết nối, thời gian phản hồi hoặc khả năng chạy song song thay đổi.

Một test trực tiếp pass chỉ cho biết tình huống mà test đó bao phủ đang đạt. Để đánh giá tác động, phải tìm những quan hệ có thể truyền thay đổi sang khu vực khác rồi chọn test kiểm chứng các quan hệ đó.

## 2. Hiểu thế nào là “lân cận” trong kiểm thử?

Có thể xác định lân cận theo nhiều loại quan hệ. Một test có thể thuộc nhiều loại cùng lúc.

| Quan hệ lân cận | Ví dụ | Test nên xem xét |
|---|---|---|
| Quan hệ gọi hàm | Hàm `calculateTax()` được gọi bởi checkout và invoice | Unit test của caller, component test và luồng tạo hóa đơn |
| Quan hệ dữ liệu | Hai module đọc/ghi cùng bảng `orders` | Repository test, migration test, truy vấn và báo cáo liên quan |
| Quan hệ contract | Service phát event `OrderPaid`, nhiều consumer nhận event đó | Contract test, consumer test và integration test event |
| Quan hệ nghiệp vụ | Thay đổi trạng thái đơn hàng ảnh hưởng refund và fulfillment | Test chuyển trạng thái, quyền và luồng nghiệp vụ kế tiếp |
| Quan hệ cấu hình | Hai job dùng chung feature flag hoặc biến môi trường | Config validation và test trên các giá trị flag liên quan |
| Quan hệ tài nguyên | Nhiều test dùng chung queue, cache, account hoặc connection pool | Test cô lập dữ liệu, concurrency và cleanup |
| Quan hệ nền tảng | Một thư viện phụ thuộc filesystem hoặc runtime | Test trên OS/runtime/browser nằm trong phạm vi hỗ trợ |
| Quan hệ triển khai | Migration hoặc artifact được nhiều service sử dụng | Deployment smoke test, backward compatibility và rollback test |

Không nên giới hạn phạm vi theo cấu trúc thư mục. Repository có thể chia code theo kỹ thuật trong khi quan hệ nghiệp vụ chạy xuyên nhiều module. Sơ đồ dependency, API catalog, schema ownership, event catalog, test coverage và lịch sử defect đều có thể giúp tìm vùng lân cận.

## 3. Bắt đầu từ thay đổi và xác định vùng ảnh hưởng

Trước khi chọn test, lập một bản ghi ngắn về thay đổi:

1. Thành phần, file, API, schema hoặc cấu hình nào đã thay đổi?
2. Hành vi trước và sau thay đổi khác nhau ở điểm nào?
3. Thành phần nào gọi, đọc, ghi, phát hoặc tiêu thụ đầu ra của phần thay đổi?
4. Có quy tắc nghiệp vụ, quyền, trạng thái hoặc dữ liệu nào liên quan?
5. Những môi trường và cấu hình nào có thể làm hành vi khác đi?
6. Lỗi trước đó xảy ra trong điều kiện nào và test nào đã tái hiện nó?

Các công cụ Git giúp tạo danh sách ứng viên ban đầu:

```bash
# Xem file và loại thay đổi trong commit
git diff --name-status <base>...HEAD

# Xem tổng quan phạm vi thay đổi
git diff --stat <base>...HEAD

# Tìm các file liên quan trong lịch sử
git log --oneline --follow -- path/to/changed-file

# Xem nội dung thay đổi của một thành phần
git diff <base>...HEAD -- src/module-a/
```

Sau đó theo đường đi thực thi: từ test đến API, service, repository, database hoặc dependency bên ngoài. Tìm cả chiều gọi đi và chiều tác động ngược. Một thay đổi trong schema có thể ảnh hưởng mọi consumer đọc schema đó, dù consumer không gọi trực tiếp code vừa sửa.

### 3.1. Phân biệt phạm vi trực tiếp và phạm vi lân cận

- **Test trực tiếp:** xác minh logic hoặc thành phần vừa thay đổi, thường là unit/component test gần nhất.
- **Test lân cận cấp 1:** xác minh caller, callee, consumer hoặc dữ liệu phụ thuộc trực tiếp.
- **Test lân cận cấp 2:** xác minh luồng nghiệp vụ và module liên quan thông qua một hoặc nhiều thành phần trung gian.
- **Test hồi quy rộng:** xác minh các luồng quan trọng của sản phẩm và phát hiện ảnh hưởng ngoài dự kiến.

Phân cấp này là cách tổ chức phạm vi, không phải quy tắc cứng. Với thay đổi contract hoặc migration có ảnh hưởng rộng, nhiều consumer có thể được xem là cấp 1. Với thay đổi nội bộ thuần túy, chỉ một vài caller trực tiếp có thể cần chạy trước.

## 4. Lập bản đồ thay đổi với test liên quan

Một ma trận tác động giúp giải thích vì sao test được chọn. Ví dụ, thay đổi hàm tính thuế dùng chung:

| Thành phần thay đổi | Quan hệ phụ thuộc | Test trực tiếp/lân cận cần chạy |
|---|---|---|
| `calculateTax()` | Hàm tính toán được sửa | Unit test cho biên thuế, làm tròn, miễn giảm và currency |
| Checkout service | Gọi hàm tính thuế | Test tổng tiền, discount, shipping và xác nhận đơn hàng |
| Invoice service | Dùng kết quả thuế để lập hóa đơn | Test dòng thuế, tổng tiền, định dạng và lưu invoice |
| Refund service | Dùng số tiền thuế đã thu để tính hoàn tiền | Test hoàn một phần, hoàn toàn phần và đơn có nhiều mức thuế |
| Reporting job | Tổng hợp doanh thu và thuế | Test đối soát số liệu theo ngày/kỳ và truy vấn báo cáo |
| API consumer | Nhận trường thuế trong response | Contract test và test tương thích consumer |

Ma trận cần ghi cả lý do không chọn một nhóm test nếu có nguy cơ bỏ sót. Ví dụ, nếu báo cáo doanh thu không dùng hàm tính thuế mới mà đọc dữ liệu đã lưu, nhóm có thể chỉ chạy test xác nhận định dạng và tính nhất quán dữ liệu thay vì chạy toàn bộ báo cáo. Quyết định đó cần dựa trên dependency thực tế.

Có thể lưu bản đồ này trong pull request hoặc test plan để reviewer thấy phạm vi đã xác minh. Khi dependency graph thay đổi, cập nhật mapping thay vì giữ danh sách test tĩnh đã lỗi thời.

## 5. Chọn test theo mức rủi ro và khả năng phát hiện

Không phải mọi test lân cận đều có chi phí và giá trị như nhau. Ưu tiên dựa trên:

- Mức độ gần với thành phần thay đổi.
- Mức độ quan trọng của chức năng và dữ liệu.
- Mức độ phức tạp của dependency và số consumer.
- Lịch sử defect ở khu vực đó.
- Khả năng phát hiện lỗi với test hiện có.
- Chi phí thực thi và độ ổn định của test.
- Phạm vi môi trường được cam kết hỗ trợ.

Một thứ tự thực thi thường hữu ích:

1. Test tái hiện defect và test trực tiếp của phần thay đổi.
2. Unit/component test của caller và dependency gần nhất.
3. Contract, repository, migration hoặc integration test liên quan.
4. Test lân cận theo luồng nghiệp vụ và dữ liệu dùng chung.
5. Test trên môi trường hoặc cấu hình có rủi ro.
6. Nhóm regression rộng hơn theo chính sách nhánh và phát hành.

Thứ tự này giúp phát hiện lỗi sớm, nhưng không có nghĩa phải chờ từng nhóm hoàn tất nếu các nhóm độc lập có thể chạy song song. Điều kiện là pipeline phải tổng hợp đủ kết quả và không bỏ qua một nhóm bắt buộc khi nhóm khác thất bại.

## 6. Các lớp kiểm tra lân cận

### 6.1. Unit và component test

Unit test kiểm tra quy tắc cục bộ của hàm hoặc lớp thay đổi. Mở rộng sang component test khi cần xác minh cách thành phần phối hợp với dependency được kiểm soát.

Nên kiểm tra:

- Giá trị bình thường, biên, rỗng, null và dữ liệu không hợp lệ.
- Exception, mã lỗi và cách caller xử lý lỗi.
- Default value, thứ tự thao tác và side effect.
- Kiểu dữ liệu, độ chính xác số, timezone hoặc encoding nếu liên quan.
- Contract nội bộ giữa các lớp hoặc module.

Unit test thường chạy nhanh và giúp định vị lỗi tốt. Tuy nhiên, mock quá nhiều có thể làm test không phát hiện contract thật đã thay đổi. Với dependency có ý nghĩa đối với tác động, bổ sung component hoặc integration test.

### 6.2. Contract và API consumer test

Khi thay đổi request/response, schema, event hoặc mã lỗi, chạy contract test của producer và consumer. Kiểm tra cả tương thích ngược nếu consumer có thể được triển khai chậm hơn producer.

Các trường hợp thường bị bỏ sót:

- Trường được đổi tên, đổi kiểu hoặc chuyển từ bắt buộc sang tùy chọn.
- Giá trị enum mới mà consumer cũ không xử lý.
- Mã lỗi hoặc thứ tự event thay đổi.
- Quy tắc phân trang, sắp xếp hoặc filter khác trước.
- Consumer phụ thuộc vào trường mặc định hoặc thứ tự dữ liệu.

Một API provider test pass không chứng minh tất cả consumer xử lý response mới đúng. Hãy chọn consumer quan trọng và chạy contract/integration test tương ứng.

### 6.3. Data, repository và migration test

Thay đổi schema, index, constraint, default, migration hoặc repository cần kiểm tra:

- Đọc/ghi bản ghi mới và dữ liệu cũ.
- Nullability, unique constraint, foreign key và cascade.
- Transaction, rollback và tính toàn vẹn khi lỗi giữa chừng.
- Truy vấn được các module khác sử dụng.
- Migration trên database đã có dữ liệu, không chỉ database rỗng.
- Tương thích giữa phiên bản ứng dụng cũ và schema mới trong giai đoạn rollout nếu kiến trúc yêu cầu.

Với migration có rủi ro, chạy test trên snapshot dữ liệu tổng hợp đại diện và xác minh cả đường nâng cấp lẫn khả năng rollback hoặc forward-fix theo chính sách hệ thống.

### 6.4. Workflow và end-to-end test

Một thay đổi nhỏ trong thành phần dùng chung có thể tác động đến luồng dài. Chọn các workflow đi qua phần thay đổi và một số workflow lân cận có thể chia sẻ trạng thái.

Ví dụ thay đổi trạng thái đơn hàng cần kiểm tra không chỉ việc chuyển sang `PAID`, mà còn luồng fulfillment, invoice, notification, refund và báo cáo. Ưu tiên luồng nghiệp vụ quan trọng và các nhánh biên như hủy đơn, thanh toán thất bại hoặc retry webhook.

Không cần chạy toàn bộ end-to-end suite cho mọi thay đổi nhỏ. Hãy chọn luồng có quan hệ rõ với thay đổi và bổ sung regression rộng hơn theo mức rủi ro.

### 6.5. Test môi trường và cấu hình

Nếu thay đổi liên quan runtime, filesystem, quyền, browser, feature flag hoặc container image, chạy test lân cận trên các môi trường bị ảnh hưởng. Ghi phiên bản thực tế và không chỉ dựa vào tên job.

Một thay đổi đường dẫn có thể cần Linux/Windows; thay đổi UI có thể cần browser engine liên quan; thay đổi runtime cần ma trận phiên bản hỗ trợ. Chọn test theo đặc tính thay đổi, không nhân tất cả test trên mọi môi trường một cách máy móc.

## 7. Xem xét tác dụng phụ do dữ liệu và trạng thái dùng chung

Tác dụng phụ thường khó thấy khi test riêng nhưng xuất hiện khi chạy cùng suite. Trước khi thực thi, xác định các tài nguyên mà test lân cận cùng sử dụng:

- Database row, schema, tenant và sequence ID.
- Cache key, session, account và feature flag.
- File tạm, thư mục output và cổng mạng.
- Queue, topic, bucket và message consumer.
- Clock, random seed và global state.
- Mock server, test account và dịch vụ sandbox.

Mỗi test nên tạo và dọn trạng thái trong phạm vi sở hữu. Khi nhiều test cần dùng chung tài nguyên, cấp namespace riêng theo run/shard hoặc dùng cơ chế đồng bộ rõ ràng. Cleanup phải chạy cả khi assertion fail, timeout hoặc job bị hủy.

Chạy test lân cận theo hai cách khi phù hợp: chạy riêng để xác minh hành vi cục bộ, rồi chạy cùng nhóm để phát hiện phụ thuộc thứ tự và tranh chấp. Nếu test riêng pass nhưng nhóm fail, kiểm tra dữ liệu dùng chung, fixture mutable, thứ tự test và concurrency trước khi tăng timeout.

## 8. Thiết kế chiến lược chạy theo vòng

Một quy trình hiệu quả có thể chia thành ba vòng:

| Vòng | Phạm vi | Mục tiêu | Thời điểm thường chạy |
|---|---|---|---|
| Vòng 1: trực tiếp | Test tái hiện defect, unit/component của phần đổi | Xác nhận thay đổi đúng mục tiêu và lỗi cũ được sửa | Trong lúc phát triển và mỗi pull request |
| Vòng 2: lân cận | Caller/consumer, contract, data, integration và workflow liên quan | Phát hiện tác dụng phụ ở dependency gần | Trước merge hoặc sau vòng 1 đạt |
| Vòng 3: hồi quy rộng | Luồng quan trọng, môi trường bắt buộc, full regression theo chính sách | Kiểm tra ảnh hưởng xa và bảo vệ phát hành | Nhánh chính, lịch chạy hoặc trước release |

```mermaid
flowchart TD
    A[Thay đổi hoặc bản sửa] --> B[Xác định dependency và vùng ảnh hưởng]
    B --> C[Chọn test trực tiếp]
    C --> D{Vòng trực tiếp đạt?}
    D -->|Không| E[Điều tra và sửa thay đổi]
    E --> C
    D -->|Có| F[Chọn test lân cận theo rủi ro]
    F --> G[Chạy caller, contract, data và workflow]
    G --> H{Có tác dụng phụ?}
    H -->|Có| I[Khoanh vùng quan hệ và tạo defect/regression]
    I --> E
    H -->|Không| J[Chạy regression rộng theo chính sách]
    J --> K[Đánh giá quality gate và lưu bằng chứng]
```

Vòng 3 có thể được kích hoạt đồng thời với một số test vòng 2 nếu hạ tầng cho phép. Sơ đồ mô tả thứ tự quyết định và điều kiện chất lượng, không bắt buộc pipeline phải chạy tuần tự tất cả job.

## 9. Ví dụ: sửa logic trạng thái đơn hàng

Giả sử defect khiến đơn hàng đã thanh toán vẫn có thể chuyển sang trạng thái `CANCELLED` khi webhook đến trễ. Nhóm sửa điều kiện chuyển trạng thái trong `OrderStateService`.

Phạm vi kiểm tra nên gồm:

| Phạm vi | Kịch bản lân cận | Lý do |
|---|---|---|
| Trực tiếp | Đơn `PAID` không được chuyển sang `CANCELLED` theo yêu cầu | Tái hiện chính defect |
| Trực tiếp | Các chuyển trạng thái hợp lệ khác vẫn hoạt động | Tránh khóa quá chặt state transition |
| Caller | Checkout hoàn tất thanh toán | Xác minh caller vẫn tạo trạng thái đúng |
| Consumer | Webhook trùng hoặc đến sai thứ tự | Xác minh idempotency và xử lý sự kiện trễ |
| Workflow | Refund và fulfillment sau khi thanh toán | Kiểm tra luồng nghiệp vụ dùng trạng thái đơn |
| Data | Bản ghi lịch sử trạng thái và transaction | Đảm bảo audit/history không bị ghi sai |
| Concurrency | Hai webhook đồng thời cập nhật cùng đơn | Phát hiện race condition |
| Regression | Hủy đơn chưa thanh toán và thanh toán thất bại | Bảo đảm nhánh nghiệp vụ khác không bị ảnh hưởng |

Chỉ chạy test “đơn đã thanh toán không được hủy” là chưa đủ. Nếu sửa bằng cách từ chối mọi yêu cầu hủy, test defect có thể pass nhưng quy trình hủy đơn chưa thanh toán sẽ bị hỏng. Kiểm tra lân cận giúp xác minh các nhánh hợp lệ bên cạnh điều kiện vừa sửa.

## 10. Ví dụ: thay đổi trường trong API response

Giả sử API `/orders/{id}` đổi trường `total` từ số nguyên theo đơn vị nhỏ nhất sang đối tượng gồm `amount` và `currency`. Ngoài test API provider, cần xác định consumer:

- Web frontend hiển thị tổng tiền.
- Mobile app dùng response để xác nhận đơn.
- Notification service tạo nội dung email.
- Reporting job đọc dữ liệu để đối soát.
- Consumer đối tác gọi API qua phiên bản được hỗ trợ.

Kiểm tra provider schema, contract của từng consumer quan trọng, trường hợp currency khác nhau, giá trị null/zero, định dạng và khả năng tương thích trong thời gian rollout. Nếu producer được triển khai trước consumer, cần xác minh chiến lược versioning hoặc giai đoạn hỗ trợ cả hai định dạng.

## 11. Dùng dependency graph và dữ liệu coverage để tự động chọn test

Ở repository lớn, chọn test thủ công cho từng thay đổi sẽ tốn thời gian và dễ bỏ sót. Có thể duy trì một đồ thị gồm:

- Node: source file, package, service, API, schema, event và test.
- Edge: gọi, import, đọc/ghi dữ liệu, phát/tiêu thụ event, triển khai cùng artifact hoặc dùng chung tài nguyên.
- Metadata: owner, mức độ quan trọng, thời lượng, môi trường, lịch sử fail và lần chạy gần nhất.

Khi có thay đổi, hệ thống có thể tìm các test liên quan theo đồ thị phụ thuộc và coverage thực tế. Dữ liệu coverage cho biết test nào từng thực thi code thay đổi; dependency graph bổ sung quan hệ contract và dữ liệu mà coverage dòng lệnh có thể không thể hiện.

Một chiến lược chọn test tự động cần có các nguyên tắc:

1. Bao gồm test trực tiếp và các consumer/caller có quan hệ đã biết.
2. Mở rộng theo độ sâu hoặc rủi ro, không chọn theo số lượng file đơn thuần.
3. Giữ các test bắt buộc của luồng trọng yếu dù chúng không xuất hiện trong coverage gần nhất.
4. Nếu không có metadata hoặc dependency graph không đầy đủ, mở rộng phạm vi hoặc chạy full suite theo chính sách.
5. Ghi lại lý do từng test được chọn hoặc loại khỏi phạm vi.
6. Định kỳ kiểm tra độ chính xác của test selection bằng cách so sánh với full regression.

Không dùng kết quả impact analysis như bằng chứng rằng mọi test không được chọn đều không bị ảnh hưởng. Nó là công cụ giảm phạm vi có kiểm soát, cần được hiệu chỉnh bằng lịch sử defect và kết quả full suite.

## 12. Đo lường chất lượng của kiểm tra lân cận

Đánh giá chiến lược không chỉ bằng thời gian chạy. Một số chỉ số hữu ích:

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Impacted test coverage | Tỷ lệ test liên quan đã được thực thi trong phạm vi dự kiến | Phát hiện vùng phụ thuộc chưa có test |
| Defect detection rate | Số defect được test lân cận phát hiện theo thời gian | Đánh giá giá trị phát hiện của nhóm test |
| Escaped defect | Defect lọt qua vòng lân cận và được phát hiện ở môi trường sau | Tìm lỗ hổng trong impact mapping hoặc test data |
| False selection | Test được chọn nhưng không liên quan theo dependency đã xác minh | Tối ưu thời gian và chất lượng mapping |
| Missed impact | Thành phần bị ảnh hưởng nhưng test selection không bao gồm | Cập nhật dependency graph và quy tắc chọn test |
| Execution duration | Thời gian từng vòng và tổng thời gian phản hồi | Cân bằng tốc độ với độ bao phủ |
| Flaky rate | Tỷ lệ test lân cận không ổn định | Tránh để nhiễu làm giảm độ tin cậy của gate |

Các chỉ số cần được diễn giải cùng nhau. Tỷ lệ test được chọn thấp không nhất thiết tốt nếu nhiều defect bị lọt; thời gian chạy nhanh không có giá trị nếu bỏ qua consumer quan trọng. Khi phát hiện defect ở vòng full regression hoặc production, truy ngược xem test lân cận nào đáng lẽ có thể phát hiện và vì sao nó không được chạy hoặc không phát hiện được.

## 13. Quản lý kết quả và bằng chứng

Mỗi vòng kiểm tra cần tạo report có thể truy vết đến cùng một thay đổi:

- Commit SHA, pull request, build/artifact ID và run ID.
- Danh sách file/thành phần thay đổi và vùng ảnh hưởng đã xác định.
- Test được chọn, lý do chọn, test không chạy và lý do loại trừ.
- Môi trường, shard, worker, seed, dữ liệu và cấu hình.
- Kết quả từng test, expected/actual, retry và thời lượng.
- Log, trace, screenshot, report và defect liên quan.
- Quality gate của từng vòng và trạng thái tổng thể.

Giữ kết quả lần đầu và mọi retry. Nếu test pass sau retry, đánh dấu riêng để người review biết test không đạt ngay lần đầu. Một test bị skip hoặc quarantine không được tính như test pass. Nếu một shard hoặc môi trường bắt buộc thiếu report, trạng thái tổng thể phải thể hiện chưa hoàn tất.

## 14. Xử lý khi test lân cận thất bại

Khi test trực tiếp pass nhưng test lân cận fail, không nên lập tức revert thay đổi. Trước hết xác định:

1. Test lân cận có chạy đạt ở baseline không?
2. Lỗi có tái hiện trên commit trước thay đổi không?
3. Test có dùng chung dữ liệu, fixture, tài nguyên hoặc dịch vụ không?
4. Thay đổi có làm thay đổi contract hoặc giả định của consumer không?
5. Lỗi có chỉ xuất hiện ở một môi trường hoặc khi chạy song song không?
6. Có thay đổi đồng thời nào khác trong dependency hoặc cấu hình không?

Phân loại thất bại thành defect sản phẩm, lỗi test, dữ liệu/môi trường, hạ tầng hoặc flaky test dựa trên bằng chứng. Nếu test lân cận vốn đã fail ở baseline, ghi nhận là lỗi tồn tại trước đó và đánh giá riêng; không quy tự động cho thay đổi mới. Nếu lỗi mới xuất hiện, tạo defect và bổ sung test tái hiện ở tầng phù hợp.

Không hạ quality gate chỉ vì test lân cận nằm ngoài module vừa sửa. Nếu quan hệ dependency đã được xác minh, lỗi đó có thể là tác dụng phụ thực sự và cần được xử lý trước khi chấp nhận thay đổi.

## 15. Những sai lầm thường gặp

- Chỉ chạy test file vừa sửa mà không tìm caller hoặc consumer.
- Chọn test theo cấu trúc thư mục thay vì dependency và luồng dữ liệu.
- Chỉ kiểm tra happy path, bỏ qua lỗi, trạng thái biên, quyền và dữ liệu cũ.
- Dùng mock khiến contract thật giữa hai thành phần không được kiểm tra.
- Chạy test riêng nhưng không chạy cùng nhóm, bỏ sót lỗi do shared state hoặc thứ tự.
- Dựa vào coverage dòng lệnh như nguồn duy nhất để chọn test.
- Bỏ qua môi trường đặc thù vì local pass.
- Tính retry-pass hoặc test bị skip thành pass sạch.
- Không ghi lý do test được chọn hoặc loại khỏi phạm vi.
- Không đối chiếu kết quả kiểm tra lân cận với full regression để phát hiện lỗ hổng chọn test.

## 16. Checklist chạy kiểm tra lân cận

- [ ] Đã xác định chính xác thay đổi và hành vi trước/sau.
- [ ] Đã lập danh sách caller, consumer, dependency, dữ liệu và contract liên quan.
- [ ] Đã phân biệt test trực tiếp, lân cận cấp 1/cấp 2 và regression rộng.
- [ ] Đã chọn test theo rủi ro, mức độ quan trọng và khả năng phát hiện.
- [ ] Đã bao gồm unit/component, contract, data/integration hoặc workflow khi phù hợp.
- [ ] Đã kiểm tra nhánh biên, lỗi, trạng thái và quyền liên quan.
- [ ] Dữ liệu, fixture, cache, queue, account và tài nguyên được cô lập hoặc đồng bộ.
- [ ] Đã chạy test riêng và theo nhóm khi cần phát hiện phụ thuộc thứ tự/concurrency.
- [ ] Môi trường bắt buộc và cấu hình liên quan đã được xác minh.
- [ ] Report giữ commit, run ID, danh sách test, lý do chọn, kết quả và artifact.
- [ ] Retry, skip, quarantine và lỗi hạ tầng được phân loại riêng.
- [ ] Các thất bại lân cận được so sánh với baseline và phân loại đúng.
- [ ] Quality gate xem xét cả test trực tiếp, test lân cận và phạm vi bắt buộc.
- [ ] Có kế hoạch full regression hoặc kiểm tra bổ sung theo rủi ro phát hành.
- [ ] Kết quả được dùng để cập nhật dependency map và bộ test hồi quy.

Chạy kiểm tra lân cận giúp phát hiện những tác dụng phụ mà test trực tiếp không bao phủ. Khi phạm vi được xác định từ quan hệ phụ thuộc, test được chọn theo rủi ro, dữ liệu và trạng thái được cô lập, và kết quả được truy vết theo từng vòng, nhóm có thể xác nhận thay đổi với độ tin cậy cao hơn mà vẫn kiểm soát được thời gian thực thi.
