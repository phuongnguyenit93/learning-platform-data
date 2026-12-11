# Thiết kế pipeline từ kiểm tra nhanh đến bộ kiểm thử đầy đủ

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, nhóm kỹ thuật học cách tổ chức kiểm thử từ khâu chuẩn bị môi trường, dữ liệu và cấu hình đến thực thi, thu thập bằng chứng, phân tích thất bại và bảo trì test suite. Tích hợp kiểm thử vào CI/CD biến những hoạt động này thành một quy trình tự động, có thể lặp lại và truy vết theo từng thay đổi mã nguồn.

Một pipeline hiệu quả cần phản hồi nhanh cho người phát triển nhưng vẫn kiểm tra đủ rủi ro trước khi phát hành. Vì vậy, pipeline nên được thiết kế theo nhiều tầng: bắt đầu bằng các kiểm tra nhanh, ít tốn tài nguyên; tiếp tục với kiểm thử tích hợp và hồi quy có phạm vi rộng; sau đó xác minh artifact trong môi trường gần với môi trường triển khai. Mỗi tầng có mục tiêu, thời gian phản hồi, điều kiện chạy và tiêu chí chấp nhận rõ ràng.

## 1. Mục tiêu và nguyên tắc thiết kế

CI (Continuous Integration) tự động tích hợp thay đổi vào nhánh chung và xác minh rằng thay đổi vẫn đáp ứng các quy tắc chất lượng. CD (Continuous Delivery hoặc Continuous Deployment, tùy cách tổ chức) mở rộng quy trình để chuẩn bị, triển khai và đưa phiên bản đã xác minh đến môi trường sử dụng. Kiểm thử là một phần xuyên suốt của cả hai: CI phát hiện lỗi sớm; CD xác minh artifact và hành vi trong môi trường triển khai.

Pipeline cần đáp ứng các mục tiêu sau:

- **Phản hồi sớm:** lỗi cú pháp, định dạng, kiểu dữ liệu, unit test và lỗi build được phát hiện trước khi tốn thời gian chạy bộ kiểm thử lớn.
- **Độ bao phủ theo rủi ro:** các luồng nghiệp vụ quan trọng, hợp đồng API, tích hợp dịch vụ và hồi quy được kiểm tra ở tầng phù hợp.
- **Kết quả có thể tái lập:** cùng commit, dependency, cấu hình và dữ liệu kiểm thử phải tạo ra bằng chứng có thể đối chiếu.
- **Chặn phát hành có căn cứ:** quality gate dựa trên tiêu chí đã thống nhất, chẳng hạn test bắt buộc đạt, không có lỗ hổng nghiêm trọng chưa xử lý và artifact được xác minh.
- **Truy vết đầu cuối:** mỗi kết quả gắn với commit, pull request, phiên bản artifact, môi trường, lần chạy, log và report.
- **Chi phí hợp lý:** thời gian runner, tài nguyên dịch vụ và mức độ bảo trì pipeline phải tương xứng với rủi ro được kiểm soát.

Không có một thứ tự cố định phù hợp cho mọi hệ thống. Quy tắc chung là đưa các kiểm tra nhanh, rẻ và có khả năng phát hiện lỗi cao lên trước; chạy song song các nhóm độc lập; chỉ cho phép bước sau bắt đầu khi các điều kiện phụ thuộc đã đạt. Những kiểm tra có thời gian dài nhưng cần thiết vẫn phải có vị trí rõ ràng trong quy trình, thay vì bị bỏ khỏi pipeline để đạt thời gian xanh ngắn hơn.

## 2. Phân tầng pipeline theo sự kiện

Không phải mọi thay đổi đều cần chạy cùng một khối lượng công việc ở cùng một thời điểm. Có thể tổ chức các tầng theo sự kiện kích hoạt:

| Sự kiện | Mục tiêu | Phạm vi kiểm tra điển hình |
|---|---|---|
| Khi tạo hoặc cập nhật pull request | Phản hồi nhanh trước khi review/merge | Format, lint, static analysis, kiểm tra kiểu, unit test, build và một số kiểm tra bảo mật nhanh |
| Khi merge vào nhánh chính | Xác minh tích hợp giữa các thay đổi | Toàn bộ fast checks, component/integration test, contract test và nhóm hồi quy quan trọng |
| Theo lịch hoặc trước phát hành | Phát hiện lỗi ít gặp và hồi quy rộng | Full regression, end-to-end, kiểm thử tương thích, hiệu năng hoặc bảo mật chuyên sâu theo nhu cầu |
| Sau khi triển khai lên staging | Xác minh artifact trong môi trường gần thực tế | Smoke test, health check, end-to-end quan trọng và kiểm tra cấu hình triển khai |
| Sau khi phát hành | Theo dõi hành vi phiên bản đang chạy | Smoke/health check, synthetic monitoring và xác minh chỉ số vận hành |

Fast checks trên pull request giúp người phát triển nhận tín hiệu sớm. Pipeline sau merge xác minh các thay đổi khi kết hợp với nhánh chính. Lịch chạy định kỳ bổ sung phạm vi dài và các kịch bản tốn kém. Nếu một thay đổi có mức rủi ro cao, pipeline có thể kích hoạt thêm kiểm tra chuyên biệt trước merge hoặc trước khi phát hành.

Việc chọn test theo file thay đổi, component hoặc dependency có thể giảm thời gian phản hồi. Tuy nhiên, cơ chế chọn lọc phải được kiểm chứng và có phương án dự phòng: khi không xác định được phạm vi ảnh hưởng, chạy bộ kiểm thử rộng hơn. Không nên để một thay đổi vượt qua cổng chất lượng chỉ vì hệ thống phân tích thay đổi bỏ sót dependency.

## 3. Cấu trúc các tầng kiểm tra

Một pipeline thường gồm các nhóm công việc sau. Tên job và thứ tự chi tiết có thể thay đổi theo kiến trúc sản phẩm.

### 3.1. Chuẩn bị và kiểm tra nhanh

Job khởi đầu lấy đúng commit, cài dependency từ lockfile, kiểm tra phiên bản công cụ và chuẩn bị cache. Sau đó chạy các kiểm tra nhanh:

- Format và lint để phát hiện quy ước mã nguồn bị vi phạm.
- Static analysis và kiểm tra kiểu để tìm lỗi có thể phát hiện mà không cần chạy ứng dụng.
- Kiểm tra cấu hình, schema, migration và các file sinh tự động nếu dự án có yêu cầu.
- Kiểm tra secret bị đưa nhầm vào repository, dependency có vấn đề đã biết và các quy tắc bảo mật cơ bản.

Các bước này thường có thời gian ngắn và dễ định vị lỗi. Nếu một kiểm tra thất bại, report nên chỉ ra file, dòng, quy tắc và cách khắc phục. Không nên gom nhiều loại kiểm tra vào một job duy nhất nếu điều đó làm mất thông tin chẩn đoán hoặc khiến người phát triển phải chạy lại toàn bộ job để biết lỗi nằm ở đâu.

### 3.2. Unit test và kiểm tra component

Unit test xác minh hành vi của đơn vị nhỏ với dependency được kiểm soát. Đây thường là tầng có số lượng test lớn, thời gian mỗi test ngắn và dễ chạy song song. Component test kiểm tra một thành phần với các dependency được thay thế hoặc dựng trong phạm vi kiểm soát, giúp phát hiện lỗi ở ranh giới bên trong ứng dụng.

Nên giữ test độc lập, dữ liệu riêng và fixture có vòng đời rõ ràng. Unit test không nên phụ thuộc thứ tự chạy, tài nguyên bên ngoài hoặc trạng thái còn sót lại từ test trước. Khi một test cần dịch vụ thật hoặc nhiều thành phần phối hợp, hãy xếp nó vào tầng tích hợp phù hợp thay vì làm cho toàn bộ unit test chậm và khó tái lập.

### 3.3. Integration test và contract test

Integration test xác minh các thành phần phối hợp với nhau qua cơ sở dữ liệu, message broker, API hoặc dịch vụ phụ trợ. Contract test xác minh hai phía giao tiếp tuân theo hợp đồng đã thống nhất, ví dụ cấu trúc request/response, kiểu dữ liệu, mã lỗi và quy tắc tương thích.

Môi trường tích hợp nên được tạo theo phiên bản và có thể tái tạo. Dùng container hoặc dịch vụ kiểm thử chuyên biệt khi phù hợp; kiểm soát migration và seed dữ liệu; cấp namespace riêng cho từng lần chạy hoặc worker. Nếu phụ thuộc dịch vụ dùng chung, cần theo dõi tải và giới hạn kết nối để tránh việc các pipeline khác làm sai lệch kết quả.

### 3.4. Full regression và end-to-end

Full regression chạy phạm vi hồi quy rộng để xác minh các hành vi đã có không bị ảnh hưởng bởi thay đổi mới. End-to-end test đi qua luồng người dùng hoặc hệ thống từ đầu đến cuối, thường bao gồm nhiều thành phần và môi trường hơn. Hai nhóm này có giá trị cao với luồng nghiệp vụ quan trọng nhưng thường chậm, nhạy với dữ liệu và dễ bị ảnh hưởng bởi môi trường.

Hãy ưu tiên các kịch bản đại diện cho rủi ro nghiệp vụ, các luồng có doanh thu hoặc dữ liệu quan trọng, phân quyền, giao dịch và tích hợp bên ngoài. Duy trì một tập smoke/e2e nhỏ để phản hồi nhanh sau deploy, đồng thời chạy bộ đầy đủ theo lịch hoặc trước các mốc phát hành. Không dùng số lượng end-to-end test làm thước đo duy nhất cho chất lượng; test ở tầng thấp hơn thường giúp định vị lỗi nhanh và ít tốn chi phí hơn.

### 3.5. Kiểm tra trước và sau triển khai

Trước khi triển khai, xác minh artifact đã được build, ký hoặc quét theo chính sách của tổ chức và có định danh bất biến. Sau khi triển khai lên staging, chạy health check, smoke test, kiểm tra cấu hình và một số luồng end-to-end quan trọng. Nếu hệ thống hỗ trợ canary hoặc rollout từng phần, theo dõi chỉ số và điều kiện rollback trước khi mở rộng phạm vi.

Một nguyên tắc quan trọng là **build một lần, promote cùng artifact** qua các môi trường. Không build lại một gói khác cho production sau khi staging đã kiểm thử một gói trước đó. Cách làm này giúp đảm bảo thứ được phát hành chính là artifact đã được xác minh.

## 4. Luồng phụ thuộc và chạy song song

Pipeline nên được mô hình hóa thành đồ thị phụ thuộc. Các job không phụ thuộc nhau có thể chạy song song; các job cần artifact hoặc môi trường từ bước trước phải chờ điều kiện tương ứng. Ví dụ:

```mermaid
flowchart TD
    A[Commit hoặc Pull Request] --> B[Checkout và cài dependency]
    B --> C[Format, lint và static analysis]
    B --> D[Unit test]
    B --> E[Build artifact]
    C --> F{Fast checks đạt?}
    D --> F
    E --> F
    F -->|Không| X[Trả report và chặn merge]
    F -->|Có, pull request| P[Chờ review và merge]
    F -->|Có, nhánh chính| G[Integration và contract test]
    G --> H[Full regression theo chính sách]
    H --> I[Triển khai staging]
    I --> J[Smoke và end-to-end]
    J --> K{Quality gate đạt?}
    K -->|Không| Y[Giữ artifact, log và điều tra]
    K -->|Có| L[Phê duyệt hoặc tự động promote]
    L --> M[Triển khai production]
    M --> N[Health check và theo dõi]
```

Sơ đồ là mô hình tham khảo. Trong thực tế, full regression có thể chạy song song với một số job kiểm tra độc lập; end-to-end cần chờ môi trường staging sẵn sàng; việc phê duyệt production phụ thuộc chính sách phát hành. Nên biểu diễn các quan hệ này trực tiếp trong cấu hình pipeline để tránh phụ thuộc ngầm vào thứ tự thực thi.

Khi chạy song song, cần cân bằng thời lượng các nhóm test. Một job chứa phần lớn test chậm sẽ trở thành nút thắt dù các job còn lại đã hoàn thành. Chia nhóm theo thời lượng lịch sử, loại test hoặc component; cập nhật cách chia khi suite thay đổi. Mỗi worker cần dữ liệu, thư mục tạm, tài khoản và tài nguyên riêng hoặc cơ chế đồng bộ được xác định rõ.

## 5. Thiết kế quality gate

Quality gate là điều kiện quyết định pipeline được chuyển sang bước tiếp theo hay phải dừng. Gate cần được thống nhất với nhóm phát triển, QA, vận hành và chủ sở hữu sản phẩm; mỗi điều kiện phải có cách đo và người chịu trách nhiệm.

Một bộ gate tham khảo:

| Gate | Điều kiện mẫu | Xử lý khi không đạt |
|---|---|---|
| Mã nguồn | Format, lint, kiểu và static analysis đạt quy tắc bắt buộc | Chặn merge, trả vị trí lỗi |
| Unit/component | Tất cả test bắt buộc đạt; không có test bị bỏ qua ngoài chính sách | Chặn bước sau, lưu report và log |
| Integration/contract | Tích hợp và hợp đồng quan trọng đạt; migration hợp lệ | Giữ artifact và môi trường để điều tra |
| Bảo mật | Không có lỗ hổng vượt ngưỡng nghiêm trọng chưa được chấp nhận ngoại lệ | Chặn merge hoặc phát hành theo chính sách |
| Regression | Bộ test bắt buộc đạt; các ngoại lệ có owner và thời hạn | Chặn promote hoặc yêu cầu quyết định có kiểm soát |
| Sau deploy | Health check và smoke test đạt trong khoảng quan sát quy định | Dừng rollout, rollback hoặc chuyển sang xử lý sự cố |

Ngưỡng coverage, hiệu năng hoặc chất lượng mã nên được dùng cùng với bằng chứng hành vi. Coverage cao không đảm bảo test xác minh đúng điều kiện; một test pass cũng không chứng minh mọi rủi ro đã được kiểm soát. Nếu cho phép ngoại lệ, cần ghi rõ lý do, người phê duyệt, phạm vi, thời hạn hết hiệu lực và biện pháp bù trừ. Tránh biến ngoại lệ tạm thời thành trạng thái mặc định.

Phân biệt lỗi bắt buộc chặn với cảnh báo thông tin. Cảnh báo giúp nhóm theo dõi xu hướng nhưng không nên tạo ra quá nhiều tín hiệu không hành động được. Ngược lại, không hạ một lỗi bắt buộc xuống cảnh báo chỉ để pipeline xanh.

## 6. Quản lý môi trường, dữ liệu và bí mật

Pipeline cần mô tả rõ môi trường kiểm thử: phiên bản runtime, dependency, cấu hình dịch vụ, schema cơ sở dữ liệu, dữ liệu khởi tạo và giới hạn tài nguyên. Dùng cấu hình có phiên bản; tránh phụ thuộc vào cấu hình thủ công trên một runner cụ thể.

Ưu tiên môi trường tạm thời hoặc có thể tái tạo cho integration và end-to-end test. Mỗi lần chạy nên có định danh riêng để tạo namespace, schema hoặc bộ dữ liệu riêng. Sau khi hoàn tất, dọn tài nguyên theo đúng phạm vi; nếu test thất bại, giữ đủ log và trạng thái cần thiết để điều tra trước khi dọn. Quy trình cleanup cần chịu được cả trường hợp job bị hủy hoặc timeout.

Secret như token, mật khẩu và khóa ký phải được lấy từ secret store hoặc cơ chế bảo mật của CI. Chỉ cấp quyền tối thiểu cho job cần dùng, giới hạn theo môi trường và thời gian; không ghi secret vào log, artifact hoặc tham số dòng lệnh có thể bị lưu lại. Job từ pull request không đáng tin cậy cần bị giới hạn quyền truy cập secret và quyền ghi vào repository.

Với dữ liệu kiểm thử, dùng dữ liệu tổng hợp hoặc đã được xử lý phù hợp với chính sách dữ liệu. Không sao chép dữ liệu nhạy cảm vào log hoặc artifact. Seed dữ liệu nên có phiên bản và có thể lặp lại; nếu dùng dữ liệu ngẫu nhiên, ghi seed để tái hiện.

## 7. Tối ưu thời gian mà vẫn giữ độ tin cậy

Tối ưu pipeline nên dựa trên số liệu thời gian của từng job, tỷ lệ cache hit, thời gian chờ runner và thời gian chờ dịch vụ. Một số biện pháp thường hữu ích:

- **Đưa kiểm tra rẻ lên trước:** format, lint, static analysis và unit test ngắn thường phát hiện lỗi sớm với chi phí thấp.
- **Chạy song song đúng chỗ:** song song hóa job độc lập và phân bổ test cân bằng; tránh tạo quá nhiều worker làm cạn CPU, RAM, kết nối hoặc dịch vụ dùng chung.
- **Dùng cache có khóa chính xác:** cache dependency hoặc kết quả build theo lockfile, phiên bản công cụ và các đầu vào liên quan. Có cơ chế vô hiệu hóa cache khi đầu vào thay đổi; không dùng cache cũ làm mất tính tái lập.
- **Tái sử dụng artifact:** truyền artifact giữa các job và promote cùng một artifact qua môi trường thay vì build lại không cần thiết.
- **Chọn test theo thay đổi có kiểm soát:** dùng dependency graph hoặc ownership để chọn test liên quan, đồng thời duy trì full regression theo lịch và trước phát hành.
- **Giảm thời gian chờ:** tối ưu cấp phát runner, khởi động dịch vụ, seed dữ liệu và teardown; đo riêng queue time với execution time.
- **Theo dõi test chậm:** tìm test có thời lượng tăng, truy vấn kém hiệu quả, sleep cố định hoặc thao tác UI không ổn định; sửa nguyên nhân thay vì chỉ tăng timeout.

Không nên tối ưu chỉ bằng cách bỏ qua test, giảm assertion, tăng timeout rộng khắp hoặc retry cho đến khi xanh. Những cách đó có thể làm thời gian và tỷ lệ pass trông tốt hơn nhưng giảm khả năng phát hiện lỗi.

## 8. Xử lý thất bại, retry và flaky test

Khi pipeline thất bại, report cần giúp xác định lỗi nằm ở mã nguồn, test, môi trường hay hạ tầng. Phân loại tối thiểu:

1. **Defect sản phẩm:** test tái hiện ổn định lỗi hành vi. Tạo defect, liên kết commit và test, lưu log cùng dữ liệu tái hiện.
2. **Lỗi test hoặc dữ liệu:** assertion sai, fixture không được reset, phụ thuộc thứ tự hoặc dữ liệu không hợp lệ. Sửa test và xác minh lại.
3. **Flaky test:** cùng đầu vào và điều kiện tương đương nhưng kết quả thay đổi không xác định. Thu thập lịch sử, seed, worker, timing và log; tìm race condition, đồng hồ, mạng hoặc trạng thái dùng chung.
4. **Lỗi hạ tầng:** runner bị mất, dịch vụ kiểm thử gián đoạn, hết tài nguyên hoặc lỗi mạng bên ngoài. Ghi nhận mã lỗi và bằng chứng từ hệ thống liên quan.

Retry chỉ nên dùng có giới hạn cho trường hợp đã xác định có thể phục hồi, chẳng hạn một lỗi tạm thời của dịch vụ hạ tầng. Lưu cả kết quả lần chạy đầu và retry; báo cáo tỷ lệ retry riêng. Một test thất bại rồi pass khi retry vẫn là tín hiệu cần điều tra. Không tự động biến kết quả retry thành trạng thái xanh không dấu vết.

Với flaky test, ghi nhận owner, mức độ ảnh hưởng, ticket theo dõi và thời hạn xử lý. Nếu cần quarantine để bảo vệ luồng phát hành, phải có chính sách rõ: test nào bị cách ly, lý do, người chịu trách nhiệm, bộ kiểm thử thay thế và thời điểm xem xét lại. Test bị quarantine không được biến mất khỏi báo cáo chất lượng.

Khi job thất bại, lưu log, report JUnit hoặc định dạng tương đương, screenshot/video nếu là UI test, cấu hình môi trường, commit, seed và artifact cần thiết. Đặt thời hạn lưu theo mục đích điều tra và chính sách bảo mật. Dùng một run ID xuyên suốt để liên kết bằng chứng giữa các job.

## 9. Ví dụ thiết kế pipeline theo ba vòng phản hồi

Giả sử nhóm phát triển một dịch vụ web có API, cơ sở dữ liệu và giao diện người dùng. Nhóm có thể tổ chức ba vòng như sau:

| Vòng | Khi chạy | Công việc | Mục tiêu vận hành |
|---|---|---|---|
| Vòng nhanh | Mỗi pull request | Lint, static analysis, unit test, build và contract test cốt lõi | Trả kết quả trong vài phút; chặn lỗi rõ ràng trước review/merge |
| Vòng tích hợp | Sau merge vào nhánh chính | Integration test, migration test, nhóm regression theo component và kiểm tra bảo mật theo chính sách | Xác minh thay đổi trong trạng thái tích hợp; giữ artifact và report |
| Vòng đầy đủ | Theo lịch và trước release | Full regression, end-to-end, tương thích, hiệu năng hoặc kiểm thử chuyên sâu | Phát hiện hồi quy ít gặp; cung cấp bằng chứng cho quyết định phát hành |

Sau khi vòng tích hợp đạt, artifact bất biến được triển khai lên staging. Smoke test kiểm tra ứng dụng khởi động, health endpoint, kết nối cơ sở dữ liệu và một số luồng nghiệp vụ trọng yếu. Bộ end-to-end lớn hơn có thể chạy tiếp theo. Nếu gate đạt, phiên bản đó được promote theo chính sách; nếu không, pipeline giữ lại bằng chứng và dừng rollout.

Các mốc thời gian trong ví dụ là mục tiêu vận hành do nhóm tự đặt, không phải ngưỡng chung cho mọi sản phẩm. Hệ thống xử lý giao dịch, hệ thống y tế hoặc hệ thống có yêu cầu tuân thủ có thể cần phạm vi kiểm tra và điều kiện chấp nhận nghiêm ngặt hơn.

## 10. Mô hình cấu hình pipeline minh họa

Đoạn dưới đây mô tả cấu trúc ở mức khái niệm, không phải cú pháp của một nhà cung cấp CI cụ thể:

```yaml
triggers:
  pull_request:
    run: [fast_checks]
  main_branch:
    run: [fast_checks, integration_checks, regression_core]
  scheduled:
    run: [fast_checks, integration_checks, full_regression, compatibility_checks]
  release:
    run: [fast_checks, integration_checks, regression_core, full_regression, security_checks, staging_validation, production_promotion]

stages:
  fast_checks:
    parallel_jobs:
      - format_lint_static_analysis
      - unit_tests
      - build_artifact
    gate: all_required_jobs_pass

  integration_checks:
    needs: [fast_checks]
    jobs:
      - component_and_integration_tests
      - contract_tests
      - migration_tests

  regression_core:
    needs: [integration_checks]
    jobs:
      - critical_regression

  full_regression:
    needs: [integration_checks]
    jobs:
      - complete_regression_suite

  compatibility_checks:
    needs: [fast_checks]
    jobs:
      - supported_runtime_and_browser_matrix

  security_checks:
    needs: [fast_checks]
    jobs:
      - dependency_and_artifact_scans

  staging_validation:
    needs: [fast_checks, regression_core, full_regression, security_checks]
    jobs:
      - deploy_immutable_artifact
      - smoke_and_end_to_end_tests

  production_promotion:
    needs: [staging_validation]
    gate: release_policy_passes
```

Khi chuyển mô hình này sang nền tảng CI thực tế, cần ánh xạ `triggers`, `needs`, `gate`, secret, artifact và môi trường vào cú pháp tương ứng. Kiểm tra cách nền tảng xử lý job bị hủy, timeout, retry, job phụ thuộc thất bại và pull request từ fork. Cấu hình phải làm rõ job nào bắt buộc, job nào chỉ cảnh báo và điều kiện nào cho phép promote.

## 11. Quan sát và bảo trì pipeline

Pipeline cũng là một hệ thống cần được theo dõi và bảo trì. Nên thu thập các chỉ số:

- Thời gian từ commit đến phản hồi đầu tiên và thời gian hoàn tất từng tầng.
- Queue time, execution time, tỷ lệ job thành công và tỷ lệ hủy.
- Tỷ lệ test pass ngay lần đầu, số lần retry, số flaky test và tuổi của các ticket flaky.
- Thời gian chạy p50/p95, mức sử dụng CPU/RAM, phút runner và chi phí dịch vụ.
- Tỷ lệ phát hiện lỗi trước merge, sau merge và sau deploy; số lần rollback hoặc hotfix liên quan đến lỗi lọt qua gate.

Theo dõi xu hướng thay vì chỉ nhìn một lần chạy. Khi thời gian tăng, xác định job nào tạo ra phần tăng; khi tỷ lệ thất bại tăng, phân loại theo test, component, môi trường và loại lỗi. Gắn dashboard với run ID và report chi tiết để người trực có thể đi từ chỉ số tổng quan đến bằng chứng cụ thể.

Rà soát pipeline khi thay đổi runtime, dependency, runner, cấu trúc repository, kiến trúc dịch vụ hoặc quy trình phát hành. Loại bỏ job trùng lặp, cập nhật test không còn phản ánh hành vi sản phẩm, luân chuyển secret và kiểm tra quyền truy cập định kỳ. Cập nhật tài liệu vận hành để người khác có thể hiểu gate, xử lý lỗi và khôi phục pipeline.

## 12. Checklist trước khi đưa pipeline vào sử dụng

- [ ] Trigger được định nghĩa cho pull request, nhánh chính, lịch chạy và phát hành.
- [ ] Kiểm tra nhanh có thời gian phản hồi phù hợp và report định vị lỗi rõ ràng.
- [ ] Unit, component, integration, contract và regression được đặt ở tầng phù hợp.
- [ ] Full regression có lịch chạy và điều kiện bắt buộc trước các mốc phát hành cần thiết.
- [ ] Quan hệ phụ thuộc giữa job được khai báo; các job độc lập được chạy song song có kiểm soát.
- [ ] Môi trường, dependency, dữ liệu và seed có thể tái tạo; tài nguyên tạm được dọn an toàn.
- [ ] Secret được bảo vệ và quyền của job tuân theo nguyên tắc tối thiểu.
- [ ] Quality gate có ngưỡng đo, owner và quy trình ngoại lệ có thời hạn.
- [ ] Retry có giới hạn; kết quả lần đầu, flaky test và quarantine đều được báo cáo.
- [ ] Artifact được định danh bất biến và cùng artifact được xác minh trước khi promote.
- [ ] Log, report, run ID và bằng chứng sau deploy được lưu theo chính sách.
- [ ] Có dashboard, owner vận hành và lịch rà soát pipeline.

Một pipeline tốt tạo ra nhịp phản hồi phù hợp với từng giai đoạn phát triển: lỗi đơn giản được phát hiện nhanh, thay đổi tích hợp được kiểm tra trong phạm vi rộng hơn và artifact chỉ được phát hành sau khi đáp ứng các gate đã thống nhất. Khi mỗi tầng có mục tiêu, bằng chứng và trách nhiệm rõ ràng, CI/CD giúp nhóm phát hiện defect sớm, vận hành test suite ổn định và đưa ra quyết định phát hành có căn cứ.
