# Vị trí của contract testing trong chiến lược kiểm thử

Contract testing là một lớp kiểm thử trong chiến lược bảo đảm chất lượng của hệ thống, đặc biệt hữu ích khi các dịch vụ được phát triển và triển khai độc lập. Nó tập trung vào những thỏa thuận tại ranh giới tích hợp: consumer gửi request hoặc message theo cách provider hỗ trợ, và provider trả về response hoặc message mà consumer có thể hiểu. Vị trí của lớp kiểm thử này nằm giữa việc kiểm tra từng thành phần riêng lẻ và việc kiểm tra toàn bộ luồng nghiệp vụ xuyên qua nhiều hệ thống.

Một chiến lược kiểm thử tốt không chọn duy nhất một loại test. Unit test kiểm tra logic nhỏ; component và integration test kiểm tra cách các thành phần bên trong một ứng dụng phối hợp; contract test kiểm tra khả năng tương thích giữa các bên tại giao diện; end-to-end test kiểm tra một số hành trình nghiệp vụ hoàn chỉnh. Các lớp này bổ sung cho nhau, vì mỗi lớp cung cấp một loại bằng chứng khác nhau.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, các lớp đó được thực hành trong bối cảnh Java/Spring với Pact, Pact Broker và Spring Cloud Contract. Mục tiêu là đặt contract testing đúng chỗ trong danh mục kiểm thử, lựa chọn tương tác cần bảo vệ, xác minh cả consumer lẫn provider, rồi nối kết quả với CI/CD và quyết định triển khai.

## 1. Vì sao cần xác định vị trí của contract testing?

Hãy hình dung hệ thống thương mại điện tử có `order-service`, `inventory-service` và `payment-service`. Khi khách hàng đặt hàng, `order-service` gọi `inventory-service` để kiểm tra tồn kho và gọi `payment-service` để tạo giao dịch. Mỗi dịch vụ có thể có bộ unit test riêng và đều vượt qua CI. Tuy nhiên, nếu `inventory-service` đổi tên trường `available` thành `inStock`, hoặc `payment-service` đổi định dạng mã giao dịch, `order-service` vẫn có thể gặp lỗi khi gọi dịch vụ thật.

Unit test của `order-service` thường dùng mock hoặc fixture do chính nhóm consumer tạo. Unit test của `inventory-service` kiểm tra logic trong provider. Cả hai bộ test đều có thể thành công mà không chứng minh được request và response giữa hai dịch vụ còn tương thích. Một end-to-end test có thể phát hiện vấn đề, nhưng để chạy nó thường cần nhiều dịch vụ, dữ liệu, cấu hình, mạng và hạ tầng cùng hoạt động. Khi số lượng dịch vụ và luồng nghiệp vụ tăng, chỉ dựa vào end-to-end test khiến phản hồi chậm và việc xác định nguyên nhân lỗi khó hơn.

Contract testing bổ sung bằng chứng ở đúng ranh giới đó. Consumer mô tả các tương tác mà nó phụ thuộc; provider xác minh rằng triển khai của mình đáp ứng các tương tác đã công bố. Các kiểm tra này có thể chạy độc lập trong pipeline của từng dịch vụ mà không cần dựng toàn bộ hành trình đặt hàng.

## 2. Bức tranh các lớp kiểm thử

Một danh mục kiểm thử cho hệ thống dịch vụ thường gồm các lớp sau:

| Lớp kiểm thử | Phạm vi | Câu hỏi được trả lời | Ví dụ trong hệ thống đặt hàng |
|---|---|---|---|
| Unit test | Hàm, lớp hoặc logic nhỏ | Quy tắc nghiệp vụ cục bộ có đúng không? | Tính tổng tiền, kiểm tra điều kiện áp dụng mã giảm giá |
| Component test | Một thành phần hoặc ứng dụng trong môi trường được kiểm soát | Các lớp và dependency nội bộ phối hợp đúng không? | `order-service` xử lý một yêu cầu đặt hàng với repository test |
| Integration test | Tích hợp giữa ứng dụng và dependency cụ thể | Ứng dụng có giao tiếp đúng với database, broker hoặc hệ thống được kết nối không? | Repository ghi đơn hàng vào PostgreSQL; consumer nhận message từ broker thử nghiệm |
| Contract test | Giao diện giữa consumer và provider | Hai bên có tuân thủ thỏa thuận về tương tác không? | `order-service` gửi request tra cứu tồn kho và nhận response theo hợp đồng |
| End-to-end test | Một luồng qua nhiều thành phần hoặc dịch vụ | Hành trình nghiệp vụ quan trọng có hoàn thành không? | Tạo đơn, giữ hàng, thanh toán và nhận xác nhận |
| Kiểm thử phi chức năng | Thuộc tính như hiệu năng, bảo mật, khả năng phục hồi | Hệ thống đáp ứng yêu cầu vận hành và bảo vệ dữ liệu không? | Đo độ trễ API, kiểm tra quyền truy cập, thử tải giờ cao điểm |

Tên gọi và ranh giới giữa component test với integration test có thể khác nhau giữa các tổ chức. Điều quan trọng là xác định rõ mỗi bộ test đang kiểm tra thành phần nào, dependency nào là thật hoặc giả lập, và loại rủi ro nào được bao phủ.

### Mô hình phân tầng

Trong ứng dụng đơn khối, người ta thường minh họa chiến lược kiểm thử bằng kim tự tháp: nhiều unit test ở đáy, ít integration test ở giữa và một số end-to-end test ở đỉnh. Với kiến trúc microservices, contract test trở thành một lớp quan trọng tại các ranh giới dịch vụ. Một mô hình tham khảo có thể biểu diễn như sau:

```mermaid
flowchart TB
    E2E[Ít end-to-end test<br/>Luồng nghiệp vụ xuyên hệ thống]
    CT[Contract test<br/>Tương tác consumer - provider]
    IT[Component và integration test<br/>Ứng dụng cùng dependency]
    UT[Nhiều unit test<br/>Logic nhỏ và quy tắc nghiệp vụ]
    UT --> IT --> CT --> E2E
```

Sơ đồ này mô tả phạm vi và mục đích, không phải quy tắc rằng số lượng contract test luôn phải lớn hơn hoặc nhỏ hơn integration test. Số lượng phù hợp phụ thuộc vào số ranh giới dịch vụ, mức độ rủi ro, số consumer, chi phí chạy test và mức độ độc lập khi triển khai. Một hệ thống có nhiều API được nhiều nhóm sử dụng có thể cần một danh mục contract test đáng kể; một hệ thống ít tích hợp có thể chỉ cần một số ít.

## 3. Contract testing đứng ở đâu giữa unit test và end-to-end test?

Contract testing tập trung vào một lát cắt hẹp hơn end-to-end test nhưng rộng hơn việc kiểm tra một hàm đơn lẻ. Nó kiểm tra giao diện mà hai thành phần dùng để giao tiếp, đồng thời cho phép mỗi bên chạy xác minh trong pipeline riêng.

Với Pact, consumer test thường chạy client thực tế của consumer trước mock provider do Pact dựng lên. Test xác nhận client tạo request như mong đợi và xử lý response theo hợp đồng. Provider verification phát lại các tương tác từ hợp đồng trên ứng dụng provider đang chạy và so sánh kết quả thực tế. Với Spring Cloud Contract, hợp đồng có thể được quản lý trong repository provider; plugin sinh test xác minh provider và stub để consumer dùng trong kiểm thử.

Như vậy, contract test không phải một bài end-to-end test rút gọn. Consumer và provider được xác minh ở hai bước riêng, thông qua hợp đồng chung. Nó cũng không phải unit test chỉ kiểm tra một lớp bằng mock tùy ý: dữ liệu tương tác được chia sẻ và kiểm tra theo thỏa thuận giữa các nhóm.

| Tiêu chí | Unit test | Contract test | End-to-end test |
|---|---|---|---|
| Đối tượng chính | Logic trong một đơn vị | Tương tác tại một ranh giới | Hành trình qua nhiều thành phần |
| Dependency | Thường được cô lập hoặc giả lập | Mock/stub ở phía consumer; provider thật trong bước verification | Thường gồm nhiều dịch vụ và hạ tầng thật hoặc gần thật |
| Tốc độ phản hồi | Thường rất nhanh | Thường nhanh hơn kiểm thử toàn hệ thống; phụ thuộc cách khởi chạy provider và dữ liệu | Thường chậm hơn và phụ thuộc môi trường nhiều hơn |
| Lỗi thường phát hiện | Sai logic cục bộ, điều kiện biên | Sai request/response, trường dữ liệu, trạng thái hoặc tương tác không tương thích | Lỗi cấu hình, phối hợp dịch vụ, luồng nghiệp vụ xuyên hệ thống |
| Giới hạn | Không chứng minh tích hợp bên ngoài đúng | Không chứng minh toàn bộ hành trình hoặc thuộc tính phi chức năng | Khó cô lập nguyên nhân và không bao phủ mọi tổ hợp tương tác |

Không nên đánh giá chất lượng của một loại test chỉ bằng số lượng hoặc thời gian chạy. Một unit test rất nhanh nhưng không thể phát hiện provider đổi cấu trúc response. Một contract test có thể phát hiện thay đổi đó, nhưng không thể chứng minh thanh toán và giữ hàng cùng hoàn tất trong một giao dịch nghiệp vụ. Cần chọn lớp kiểm thử theo câu hỏi muốn trả lời.

## 4. Ví dụ phân bổ kiểm thử cho order-service và inventory-service

Giả sử `order-service` sử dụng API `GET /api/products/{sku}` của `inventory-service`. Response chứa `sku`, `available` và `quantity`. Chiến lược kiểm thử có thể phân bổ như sau:

| Bộ test | Nơi đặt test | Nội dung kiểm tra | Rủi ro được phát hiện |
|---|---|---|---|
| Unit test cho quy tắc đặt hàng | `order-service` | Nếu `available=false` thì không tạo đơn; nếu đủ hàng thì tiếp tục | Sai quyết định nghiệp vụ trong consumer |
| Consumer contract test | `order-service` | HTTP client gửi đúng method, path, header; client đọc được response theo hợp đồng | Consumer tạo request sai hoặc kỳ vọng response không đúng |
| Provider verification | `inventory-service` | API thật trả status, header và body phù hợp với các Pact interaction hoặc hợp đồng đã định nghĩa | Provider thay đổi gây phá vỡ consumer |
| Integration test của provider | `inventory-service` | Controller, service, repository và database phối hợp đúng | Mapping, truy vấn hoặc transaction nội bộ bị lỗi |
| End-to-end test | Môi trường tích hợp | Khách hàng tạo đơn và hệ thống hoàn thành các bước cần thiết | Lỗi điều phối giữa tồn kho, đơn hàng, thanh toán và các thành phần khác |

Nếu provider đổi `available` thành `inStock`, provider verification sẽ thất bại với hợp đồng yêu cầu `available`. Nhóm phát triển có thể nhìn thấy lỗi tương thích ngay trong pipeline của provider. Nếu nhóm quyết định thay đổi API, họ cần phối hợp với consumer để có phương án chuyển đổi phù hợp, chẳng hạn duy trì trường cũ trong một giai đoạn, phát hành phiên bản API mới hoặc cập nhật đồng bộ các consumer có liên quan.

Nếu `order-service` gửi sai đường dẫn `/api/product/SKU-42`, consumer contract test có thể phát hiện vì mock server chỉ nhận tương tác được khai báo. Nếu response đúng hợp đồng nhưng logic tính tổng đơn hàng sai, unit test của `order-service` mới là lớp phù hợp để phát hiện. Nếu từng dịch vụ hoạt động đúng nhưng toàn bộ luồng giữ hàng và thanh toán không phối hợp được, cần integration hoặc end-to-end test tương ứng.

## 5. Xác định những tương tác nào cần hợp đồng

Không nhất thiết phải tạo hợp đồng cho mọi endpoint hoặc mọi trường dữ liệu. Hợp đồng là một tài sản cần được viết, xác minh, quản lý phiên bản và cập nhật khi giao diện thay đổi. Nên ưu tiên những tương tác có rủi ro tích hợp cao hoặc có nhiều nhóm phụ thuộc.

Các yếu tố giúp xác định mức ưu tiên gồm:

- **Mức độ quan trọng của nghiệp vụ:** tương tác ảnh hưởng đến đặt hàng, thanh toán, quyền truy cập hoặc dữ liệu cốt lõi thường cần được bảo vệ kỹ.
- **Mức độ độc lập khi phát hành:** consumer và provider có thể triển khai ở thời điểm khác nhau hay không; nếu có, rủi ro lệch phiên bản tăng lên.
- **Số lượng consumer:** provider được nhiều dịch vụ hoặc ứng dụng sử dụng thường cần theo dõi tương thích chặt chẽ hơn.
- **Tần suất thay đổi giao diện:** API hoặc message thường xuyên thay đổi có nguy cơ gây hồi quy cao.
- **Khả năng gây thiệt hại khi sai:** sai kiểu dữ liệu, thiếu trường hoặc thay đổi ý nghĩa trạng thái có thể ảnh hưởng đến tiền, tồn kho hay quyền hạn.
- **Khả năng kiểm thử bằng lớp khác:** nếu một ranh giới khó được bao phủ ổn định bằng integration test hoặc end-to-end test, contract test có thể đem lại phản hồi sớm và rõ hơn.

Một cách thực tế là bắt đầu với một số tương tác quan trọng nhất, sau đó mở rộng theo dữ liệu lỗi production, thay đổi API và nhu cầu của các nhóm consumer. Không nên tạo hợp đồng chỉ để đạt một tỷ lệ endpoint được bao phủ nếu những hợp đồng đó không thể hiện nhu cầu thực tế của consumer.

### Phạm vi tương tác cần mô tả

Với mỗi tương tác được chọn, hãy xác định các trường hợp có ý nghĩa với consumer. Ví dụ API tra cứu tồn kho có thể cần các trường hợp:

| Tình huống | Điều consumer cần biết | Điều hợp đồng nên bảo vệ |
|---|---|---|
| Sản phẩm tồn tại và còn hàng | Có thể tiếp tục đặt hàng | Request tra cứu và response thành công với `available=true` |
| Sản phẩm tồn tại nhưng hết hàng | Không được xác nhận hàng có sẵn | Response thể hiện trạng thái hết hàng theo quy ước đã thống nhất |
| Không tìm thấy SKU | Xử lý sản phẩm không tồn tại | Mã trạng thái và body lỗi mà consumer dựa vào |
| Request thiếu hoặc sai tham số | Xử lý đầu vào không hợp lệ | Quy tắc validation và phản hồi lỗi nếu đây là hành vi consumer cần |
| Provider tạm thời không khả dụng | Retry hoặc báo lỗi phù hợp | Hành vi timeout/lỗi chỉ khi công cụ và chiến lược kiểm thử hỗ trợ mô tả rõ tương tác đó |

Hợp đồng nên ghi lại các trường và điều kiện consumer thực sự sử dụng. Dùng matcher linh hoạt cho những giá trị được phép thay đổi, nhưng giữ điều kiện chính xác với những giá trị có ý nghĩa nghiệp vụ. Nếu consumer cần trường `available` có giá trị `true` trong một tình huống cụ thể, chỉ kiểm tra trường đó có kiểu boolean là chưa đủ.

## 6. Kết hợp Pact và Spring Cloud Contract trong chiến lược

Pact và Spring Cloud Contract cung cấp cách triển khai contract testing, nhưng công cụ không tự quyết định chiến lược kiểm thử. Nhóm vẫn cần xác định ranh giới quan trọng, tương tác cần bảo vệ, trạng thái dữ liệu, phiên bản hợp đồng và cách xử lý khi verification thất bại.

**Pact** thường được dùng theo hướng consumer-driven. Consumer định nghĩa tương tác bằng Pact DSL và chạy test với mock provider. Hợp đồng được công bố lên Pact Broker cùng thông tin phiên bản. Provider tải các hợp đồng phù hợp và xác minh trên ứng dụng thực tế. Broker lưu kết quả xác minh và trạng thái triển khai để hỗ trợ đánh giá liệu một phiên bản có thể triển khai cùng các phiên bản đang hoạt động hay không.

**Spring Cloud Contract** thường được dùng khi provider quản lý các hợp đồng trong repository của mình. Plugin sinh kiểm thử provider từ hợp đồng và đóng gói stub để consumer có thể chạy kiểm thử mà không cần khởi động provider thật. Cách này phù hợp với quy trình build Spring và cách tổ chức mà provider sở hữu định nghĩa giao diện.

Hai công cụ có thể cùng xuất hiện trong một tổ chức nếu các nhóm dịch vụ có yêu cầu và hệ sinh thái khác nhau. Tuy nhiên, với một ranh giới tích hợp, nên xác định rõ nguồn hợp đồng có thẩm quyền và cách các bên phối hợp thay đổi. Duy trì hai bộ hợp đồng độc lập cho cùng một tương tác mà không có quy trình đồng bộ dễ dẫn đến sai lệch và tăng chi phí bảo trì.

## 7. Đặt contract testing vào CI/CD

Contract testing phát huy giá trị khi được chạy tự động ở các thời điểm phù hợp trong vòng đời thay đổi. Một quy trình tham khảo cho Pact có thể gồm:

```mermaid
flowchart TD
    A[Thay đổi consumer] --> B[Unit test và consumer contract test]
    B --> C[Publish pact với version và branch]
    C --> D[Provider CI lấy hợp đồng]
    D --> E[Khởi chạy provider và chuẩn bị provider state]
    E --> F[Provider verification]
    F --> G{Tất cả tương tác cần thiết đều đạt?}
    G -->|Không| H[Chặn pipeline và điều tra sai lệch]
    G -->|Có| I[Đánh giá khả năng triển khai]
    I --> J{Can I deploy?}
    J -->|Không| H
    J -->|Có| K[Triển khai và ghi nhận deployment]
```

Ở phía consumer, CI chạy unit test và consumer contract test. Khi test thành công, pipeline công bố hợp đồng gắn với version identifier ổn định, thường là commit SHA, cùng branch phù hợp. Ở phía provider, CI lấy các hợp đồng liên quan, khởi chạy ứng dụng trong môi trường kiểm thử, chuẩn bị provider state và chạy verification. Trước khi triển khai, pipeline có thể dùng kết quả từ Broker để kiểm tra khả năng tương thích với các phiên bản consumer/provider đã được ghi nhận là đang triển khai. Sau khi triển khai thành công, pipeline ghi nhận version và môi trường để dữ liệu tương thích tiếp tục phản ánh thực tế.

Với Spring Cloud Contract, pipeline thường sinh test và stub trong quá trình build provider, chạy test xác minh, đóng gói stub rồi công bố artifact để consumer sử dụng. Consumer CI lấy stub đúng phiên bản và chạy các bài kiểm thử tích hợp cần thiết. Dù cách tổ chức khác nhau, nguyên tắc chung là kiểm tra hợp đồng trước khi phát hành và đảm bảo consumer sử dụng đúng artifact tương ứng với phiên bản provider.

Một pipeline có thể được diễn đạt ở mức khái niệm như sau:

```yaml
consumer_pipeline:
  - run_unit_tests
  - run_consumer_contract_tests
  - publish_contract_with_commit_version

provider_pipeline:
  - start_provider_for_test
  - prepare_provider_states
  - verify_relevant_contracts
  - evaluate_deployment_compatibility
  - deploy_and_record_version
```

Đây là cấu trúc minh họa, không phải cú pháp cấu hình trực tiếp cho một CI server cụ thể. Các lệnh, credentials, cách khởi chạy Spring Boot và cách publish artifact phải được cấu hình theo hệ thống build đang sử dụng.

## 8. Dữ liệu kiểm thử và độ tin cậy của từng lớp

Một chiến lược kiểm thử chỉ đáng tin cậy nếu các test có thể chạy lặp lại và kết quả phản ánh đúng hành vi cần kiểm tra. Contract test có thể thất bại vì provider không tương thích, nhưng cũng có thể thất bại do dữ liệu provider state không được chuẩn bị đúng hoặc môi trường kiểm thử trỏ nhầm ứng dụng.

Với Pact, tên provider state trong hợp đồng cần được ánh xạ tới hàm chuẩn bị dữ liệu của provider. Với Spring Cloud Contract, test base class hoặc cấu hình test có thể chuẩn bị trạng thái tương ứng cho các test được sinh ra. Nên dùng dữ liệu cô lập theo test, dọn dẹp sau khi chạy và đảm bảo các test song song không ghi đè dữ liệu của nhau. Testcontainers, database riêng cho test hoặc fixture có thể tái tạo là những lựa chọn thường dùng trong ứng dụng Java/Spring.

Các lớp kiểm thử có yêu cầu dữ liệu khác nhau:

- Unit test nên dùng dữ liệu nhỏ, rõ ràng và không phụ thuộc dịch vụ ngoài.
- Integration test nên kiểm tra tương tác với dependency cụ thể bằng môi trường có thể kiểm soát, chẳng hạn database hoặc message broker trong container.
- Contract test cần dữ liệu đúng với provider state và chỉ bao phủ những tương tác được hợp đồng mô tả.
- End-to-end test cần dữ liệu và môi trường đại diện cho hành trình nghiệp vụ, nhưng phải tránh phụ thuộc vào thứ tự chạy hoặc dữ liệu tồn dư từ lần chạy trước.

Không dùng chung một tập dữ liệu biến đổi tùy tiện cho mọi lớp test. Khi một test phụ thuộc vào kết quả của test khác, chạy song song hoặc chạy lại sau lỗi có thể tạo ra lỗi chập chờn. Hãy làm rõ ai chuẩn bị dữ liệu, dữ liệu tồn tại trong bao lâu và thành phần nào chịu trách nhiệm dọn dẹp.

## 9. Những lỗi thường gặp khi thiết kế chiến lược

**Dùng end-to-end test để kiểm tra mọi tương tác.** Khi mọi thay đổi API đều cần dựng toàn bộ hệ thống, phản hồi chậm và khó xác định dịch vụ gây lỗi. Hãy dùng contract test cho các thỏa thuận giữa consumer và provider, giữ end-to-end test cho một số luồng nghiệp vụ có giá trị cao.

**Xem stub là bằng chứng provider thật hoạt động đúng.** Stub phản ánh hành vi được mô tả trong hợp đồng. Consumer chạy thành công với stub chỉ chứng minh consumer tương thích với hợp đồng đó. Provider vẫn phải chạy verification trên triển khai thực tế.

**Tạo hợp đồng cho mọi chi tiết nội bộ.** Ràng buộc các trường hoặc giá trị mà consumer không dùng làm hợp đồng mong manh. Khi provider thay đổi một chi tiết không ảnh hưởng consumer, test vẫn có thể thất bại không cần thiết. Chỉ mô tả những gì consumer cần và những quy tắc thực sự phải được bảo đảm.

**Chỉ kiểm tra trường hợp thành công.** API thường có các phản hồi lỗi hoặc trạng thái nghiệp vụ quan trọng. Nếu consumer phụ thuộc vào mã `404`, `409` hoặc cấu trúc lỗi, hãy mô tả và kiểm tra các tương tác đó. Không cần mô tả mọi mã HTTP có thể có nếu consumer không sử dụng chúng.

**Không quản lý phiên bản hợp đồng.** Ghi đè hoặc tái sử dụng version identifier cho nội dung khác nhau làm mất khả năng truy vết. Hãy gắn hợp đồng với version của build và cập nhật trạng thái triển khai sau khi phát hành.

**Đánh đồng contract test với kiểm thử hiệu năng hoặc bảo mật.** Hợp đồng có thể mô tả cấu trúc và hành vi giao diện, nhưng không chứng minh API chịu được tải lớn, không có lỗ hổng hay đáp ứng SLA. Những thuộc tính đó cần các bộ test chuyên biệt.

**Không phân tích nguyên nhân khi verification thất bại.** Một lỗi có thể đến từ thay đổi API, hợp đồng cũ, provider state sai, cấu hình target sai hoặc ứng dụng chưa khởi động. Báo cáo CI nên chỉ rõ consumer, provider, interaction, version và phần response không khớp để nhóm xử lý đúng nguyên nhân.

## 10. Đánh giá hiệu quả của chiến lược

Không nên chỉ đo chiến lược bằng số lượng test hoặc tỷ lệ dòng code được thực thi. Những chỉ số đó không cho biết các ranh giới quan trọng có được bảo vệ hay không. Có thể theo dõi các tín hiệu sau:

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Tỷ lệ tương tác quan trọng có hợp đồng | Mức độ bao phủ các ranh giới đã được xác định là rủi ro cao | Phát hiện dịch vụ hoặc consumer quan trọng chưa có hợp đồng |
| Tỷ lệ provider verification thành công | Mức độ phù hợp giữa triển khai provider và hợp đồng đang áp dụng | Theo dõi hồi quy giao diện và độ ổn định của test data |
| Thời gian phản hồi khi thay đổi hợp đồng bị lỗi | Thời gian từ lúc tạo thay đổi đến khi pipeline phát hiện không tương thích | Xác định pipeline có phát hiện lỗi đủ sớm hay không |
| Số lần lỗi tương thích sau triển khai | Những thay đổi phá vỡ tích hợp lọt qua quy trình trước phát hành | Đánh giá hiệu quả thực tế và bổ sung tương tác còn thiếu |
| Tỷ lệ test chập chờn | Mức độ lặp lại ổn định của các bộ contract test | Tìm vấn đề về provider state, môi trường và dữ liệu dùng chung |

Các chỉ số cần được đọc cùng bối cảnh. Tỷ lệ verification thành công cao có thể phản ánh provider ổn định, nhưng cũng có thể do hợp đồng chưa bao phủ những tương tác quan trọng. Số lượng hợp đồng lớn không tự động đồng nghĩa với chiến lược tốt. Hãy đối chiếu số liệu với sự cố tích hợp, thay đổi giao diện và phản hồi của các nhóm consumer.

## 11. Cách triển khai theo từng bước

Để đưa contract testing vào một chiến lược đang tồn tại, có thể bắt đầu theo trình tự sau:

1. **Lập bản đồ ranh giới dịch vụ.** Xác định consumer, provider, giao thức và nhóm sở hữu từng tích hợp.
2. **Chọn một tương tác có rủi ro cao.** Ưu tiên API hoặc message ảnh hưởng đến nghiệp vụ quan trọng, có nhiều consumer hoặc thường xuyên thay đổi.
3. **Bổ sung test ở đúng lớp.** Giữ unit test cho logic cục bộ, thêm consumer contract test và provider verification cho tương tác đã chọn, duy trì integration test cho dependency nội bộ.
4. **Chuẩn hóa dữ liệu và phiên bản.** Làm cho provider state tái lập được; gắn hợp đồng với version build và branch phù hợp.
5. **Tích hợp pipeline.** Chạy test trong CI, công bố hợp đồng hoặc stub, xác minh provider và kiểm tra khả năng triển khai trước khi phát hành.
6. **Mở rộng theo bằng chứng.** Khi có lỗi tích hợp, thay đổi giao diện hoặc consumer mới, xem xét bổ sung tương tác vào hợp đồng và cập nhật test tương ứng.

Ví dụ, một nhóm có thể bắt đầu với API kiểm tra tồn kho vì sai lệch ở đây có thể khiến hệ thống nhận đơn khi không đủ hàng. Sau khi quy trình consumer test, provider verification và quản lý phiên bản hoạt động ổn định, nhóm có thể áp dụng cách làm tương tự cho API thanh toán hoặc message xác nhận đơn hàng. Việc mở rộng nên dựa trên rủi ro và nhu cầu tích hợp thực tế.

## 12. Nguyên tắc cần ghi nhớ

- Unit test bảo vệ logic cục bộ; integration test bảo vệ cách ứng dụng làm việc với dependency; contract test bảo vệ thỏa thuận tại ranh giới consumer/provider; end-to-end test xác minh một số hành trình nghiệp vụ hoàn chỉnh.
- Contract testing nên bổ sung cho các lớp kiểm thử khác. Không một lớp riêng lẻ nào chứng minh toàn bộ chất lượng của hệ thống.
- Consumer test và provider verification là hai phần cần phối hợp. Stub hỗ trợ kiểm thử consumer; provider thật vẫn phải được xác minh.
- Hãy ưu tiên hợp đồng cho tương tác quan trọng, mô tả đúng điều consumer sử dụng và quản lý rõ trạng thái dữ liệu cùng phiên bản.
- CI/CD nên phát hiện sai lệch trước triển khai và lưu thông tin phiên bản đã triển khai để đánh giá tương thích trong môi trường thực tế.
- Pact, Pact Broker và Spring Cloud Contract là phương tiện triển khai. Hiệu quả cuối cùng phụ thuộc vào cách nhóm lựa chọn ranh giới, thiết kế tương tác và duy trì chiến lược kiểm thử.

Khi đặt contract testing đúng vị trí, nhóm có thể phát hiện thay đổi phá vỡ tích hợp sớm trong pipeline của từng dịch vụ, giảm phụ thuộc vào các bài kiểm thử toàn hệ thống tốn kém và vẫn giữ end-to-end test cho những hành trình cần xác minh từ đầu đến cuối. Chiến lược hiệu quả là chiến lược kết hợp các lớp kiểm thử theo rủi ro, phạm vi và loại bằng chứng mà mỗi lớp có thể cung cấp.
