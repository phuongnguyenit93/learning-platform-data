# Triển khai thành công về kỹ thuật khác với thay đổi thành công về nghiệp vụ

Một phiên bản có thể được triển khai hoàn tất, mọi tiến trình đều chạy và các endpoint đều trả về phản hồi bình thường, nhưng người dùng vẫn không hoàn thành được công việc của họ. Chẳng hạn, dịch vụ thanh toán vẫn trả HTTP 200 nhưng một thay đổi về quy tắc tính thuế khiến tổng tiền đơn hàng sai. Hệ thống đã triển khai thành công về mặt kỹ thuật; thay đổi đó lại thất bại về mặt nghiệp vụ.

Vì vậy, đánh giá một lần phát hành cần trả lời hai câu hỏi riêng:

1. **Hệ thống đã đưa phiên bản mới vào môi trường đích một cách an toàn và ổn định chưa?**
2. **Phiên bản mới có giúp người dùng và tổ chức đạt được kết quả mong muốn mà không làm suy giảm các kết quả quan trọng khác không?**

Hai câu hỏi liên quan chặt chẽ, nhưng không thể thay thế cho nhau. Hiểu rõ ranh giới này giúp đội ngũ triển khai chọn đúng tín hiệu kiểm tra, phát hiện lỗi sớm và quyết định tiếp tục, tạm dừng hay hoàn tác dựa trên bằng chứng.

## 1. Thành công kỹ thuật và thành công nghiệp vụ đo lường điều gì?

**Thành công kỹ thuật** mô tả khả năng đưa artifact và cấu hình của phiên bản mới vào môi trường đích, khởi động các thành phần cần thiết, kết nối được với phụ thuộc và duy trì các thuộc tính vận hành chấp nhận được. Đây là câu hỏi về trạng thái và độ tin cậy của hệ thống.

Các tín hiệu kỹ thuật thường gồm:

- Artifact được tạo từ đúng commit, có phiên bản xác định và được chuyển đến đúng môi trường.
- Cấu hình, biến môi trường, secret, quyền truy cập và kết nối dịch vụ phụ thuộc hợp lệ.
- Tiến trình khởi động thành công; readiness check cho biết instance có thể nhận lưu lượng.
- Tỷ lệ lỗi, độ trễ, mức sử dụng CPU/bộ nhớ và các chỉ số vận hành nằm trong ngưỡng cho phép.
- Log, trace và metric đủ để xác định tình trạng của phiên bản sau khi triển khai.
- Các bước triển khai, điều phối lưu lượng và xác minh hạ tầng hoàn tất đúng quy trình.

**Thành công nghiệp vụ** mô tả việc thay đổi có tạo ra kết quả đúng cho người dùng và quy trình kinh doanh hay không. Câu hỏi ở đây là hệ thống có thực hiện đúng ý nghĩa nghiệp vụ, có giúp người dùng hoàn thành tác vụ và có cải thiện hoặc duy trì các chỉ số mà tổ chức quan tâm hay không.

Các tín hiệu nghiệp vụ có thể gồm:

- Người dùng hoàn thành được hành trình quan trọng, chẳng hạn đăng ký, đặt hàng, thanh toán hoặc tạo báo cáo.
- Dữ liệu và kết quả tính toán đúng theo quy tắc nghiệp vụ.
- Tỷ lệ hoàn thành tác vụ, tỷ lệ chuyển đổi, tỷ lệ giao dịch thành công hoặc thời gian xử lý không suy giảm ngoài dự kiến.
- Các nhóm người dùng, khu vực, loại tài khoản và phương thức thanh toán quan trọng đều hoạt động đúng.
- Khi thay đổi nhằm cải thiện một chỉ số, kết quả thực tế tiến gần mục tiêu đã đặt ra.
- Khi thay đổi chỉ nhằm bảo trì hoặc nâng cấp, các kết quả nghiệp vụ hiện có vẫn được duy trì.

| Khía cạnh | Thành công kỹ thuật | Thành công nghiệp vụ |
|---|---|---|
| Câu hỏi chính | Phiên bản có chạy ổn định trong môi trường đích không? | Người dùng có đạt được kết quả đúng không? |
| Đối tượng quan sát | Artifact, tiến trình, hạ tầng, API, phụ thuộc | Hành trình người dùng, giao dịch, dữ liệu, quy trình |
| Tín hiệu tiêu biểu | Readiness, error rate, latency, resource usage | Task completion, conversion, transaction success, data correctness |
| Thời điểm | Có thể kiểm tra ngay khi triển khai | Có thể cần thời gian và đủ lượng hoạt động để đánh giá |
| Người cùng chịu trách nhiệm | Platform, SRE, DevOps, đội phát triển | Product, nghiệp vụ, vận hành và đội phát triển |

Không nên xem một chỉ số riêng lẻ là đại diện cho toàn bộ thành công. Ví dụ, doanh thu có thể bị ảnh hưởng bởi mùa vụ hoặc chiến dịch tiếp thị; tỷ lệ HTTP 2xx có thể cao trong khi nghiệp vụ phía sau vẫn sai. Cần kết hợp nhiều tín hiệu phù hợp với mục tiêu của lần phát hành.

## 2. Phân biệt deploy, release và adoption

Ba khái niệm này giúp xác định chính xác thay đổi đang ở giai đoạn nào:

- **Deploy (triển khai):** đưa artifact, cấu hình hoặc phiên bản mới vào một môi trường. Sau bước này, mã mới có thể đã nằm trên máy chủ nhưng chưa chắc người dùng đã nhìn thấy tính năng.
- **Release (phát hành):** cho phép một nhóm người dùng hoặc toàn bộ người dùng sử dụng thay đổi. Việc bật feature flag, mở quyền truy cập hoặc chuyển lưu lượng có thể là một phần của bước này.
- **Adoption (tiếp nhận và sử dụng):** người dùng thực sự biết đến, sử dụng và hoàn thành công việc với thay đổi mới.

Một đội ngũ có thể deploy thành công nhưng chủ động chưa release tính năng bằng feature flag. Ngược lại, một tính năng có thể đã được release nhưng adoption thấp vì cách sử dụng khó hiểu hoặc không giải quyết đúng nhu cầu.

Tách các giai đoạn này giúp thu hẹp phạm vi xử lý khi có vấn đề. Nếu artifact đã deploy nhưng feature flag chưa bật, lỗi trong trải nghiệm người dùng có thể nằm ở cấu hình release. Nếu tính năng đã mở cho người dùng nhưng ít người sử dụng, cần kiểm tra giá trị và trải nghiệm sản phẩm thay vì chỉ xem lại trạng thái của pod hoặc máy chủ.

## 3. Ví dụ: dịch vụ thanh toán khỏe mạnh nhưng kết quả kinh doanh suy giảm

Giả sử một phiên bản mới của dịch vụ đặt hàng được triển khai để thay đổi cách tính thuế và phí giao hàng.

Sau khi deploy:

- Tất cả instance đều ở trạng thái Ready.
- API tạo đơn hàng phản hồi nhanh.
- Tỷ lệ lỗi HTTP 5xx không tăng.
- CPU và bộ nhớ vẫn trong ngưỡng bình thường.
- Pipeline CI/CD báo các bước triển khai hoàn tất.

Những dấu hiệu này cho thấy nền tảng và ứng dụng đang hoạt động ổn định. Tuy nhiên, sau khi mở phiên bản mới cho người dùng, đội ngũ quan sát thấy nhiều khách hàng rời khỏi bước xác nhận đơn hàng. Khi kiểm tra sâu hơn, tổng tiền hiển thị ở trang xác nhận không khớp với tổng tiền được tính ở bước thanh toán do quy tắc làm tròn thuế khác nhau.

Đây là một lỗi nghiệp vụ có thể không làm tiến trình dừng, không khiến endpoint trả lỗi HTTP và không tạo ra cảnh báo hạ tầng. Nếu chỉ dựa vào dashboard kỹ thuật, đội ngũ có thể kết luận nhầm rằng lần phát hành đã thành công.

Ví dụ này cho thấy cần kiểm tra cả hai lớp:

- Ở lớp kỹ thuật: API có sẵn sàng, có đáp ứng nhanh và ổn định không?
- Ở lớp nghiệp vụ: tổng tiền có đúng, đơn hàng có được thanh toán và xác nhận chính xác không?

Trong thiết kế hệ thống, phản hồi HTTP thành công chỉ xác nhận rằng yêu cầu đã được xử lý ở mức giao thức. Nó không tự chứng minh rằng kết quả nghiệp vụ là đúng. Một API có thể trả HTTP 200 cùng một kết quả hợp lệ về cú pháp nhưng sai về ý nghĩa.

## 4. Xác minh theo nhiều lớp

Một quy trình xác minh tốt đi từ thành phần thấp đến hành trình người dùng. Mỗi lớp trả lời một nhóm câu hỏi riêng.

| Lớp xác minh | Cần kiểm tra | Ví dụ bằng chứng |
|---|---|---|
| Artifact | Đúng phiên bản, nguồn build và tính toàn vẹn? | Commit SHA, image digest, chữ ký artifact |
| Môi trường và cấu hình | Đúng đích triển khai và cấu hình? | Environment, secret reference, config validation |
| Hạ tầng và tiến trình | Instance có khởi động và sẵn sàng? | Process state, liveness, readiness, capacity |
| Ứng dụng và dịch vụ | API và phụ thuộc có hoạt động? | API smoke test, dependency check, error rate |
| Hành trình người dùng | Tác vụ đầu-cuối có hoàn thành? | Synthetic journey, end-to-end test, transaction trace |
| Kết quả nghiệp vụ | Kết quả có đúng và đạt mục tiêu? | Đối soát dữ liệu, completion rate, conversion, support signal |

### Health check không thay thế kiểm thử nghiệp vụ

Health check thường có hai mục đích khác nhau:

- **Liveness check** giúp xác định tiến trình còn hoạt động hay đã rơi vào trạng thái cần khởi động lại. Một liveness check tốt không nên phụ thuộc quá nhiều vào dịch vụ bên ngoài, nếu không sự cố của một phụ thuộc có thể khiến nhiều instance liên tục khởi động lại.
- **Readiness check** cho biết instance đã sẵn sàng nhận lưu lượng hay chưa, ví dụ ứng dụng đã nạp cấu hình và hoàn tất khởi tạo cần thiết.

Cả hai đều hữu ích cho điều phối triển khai, nhưng không kiểm tra đầy đủ các quy tắc nghiệp vụ. Một readiness check có thể thành công trong khi luồng hoàn tiền, tính phí hoặc phân quyền vẫn sai. Vì vậy, cần bổ sung smoke test và kiểm tra đầu-cuối cho các hành trình quan trọng.

### Kiểm tra đầu-cuối cần xác nhận kết quả

Một bài kiểm tra đầu-cuối có giá trị cần xác nhận trạng thái nghiệp vụ cuối cùng, không chỉ xác nhận các bước kỹ thuật đã được gọi. Ví dụ, kiểm thử thanh toán nên xác nhận giao dịch có trạng thái đúng, số tiền đúng và bản ghi đơn hàng nhất quán. Nếu dùng dữ liệu thử nghiệm, cần bảo đảm dữ liệu được cô lập và không tạo giao dịch thật ngoài ý muốn.

Với các hệ thống có nhiều dịch vụ, trace phân tán giúp nối một hành trình từ giao diện qua gateway đến các dịch vụ nghiệp vụ. Khi một bước trả kết quả sai, trace cùng log có cấu trúc và correlation ID giúp xác định nơi phát sinh sai lệch.

## 5. Chiến lược rollout giúp giới hạn rủi ro, nhưng không tự chứng minh thành công

Các chiến lược rollout kiểm soát cách phiên bản mới tiếp cận môi trường và người dùng:

- **Rolling deployment:** thay instance cũ lần lượt bằng instance mới. Cần bảo đảm hai phiên bản có thể cùng hoạt động trong giai đoạn chuyển tiếp, đặc biệt khi cùng đọc và ghi dữ liệu.
- **Blue-green deployment:** duy trì hai môi trường tương ứng; kiểm tra môi trường mới rồi chuyển lưu lượng sang đó. Cách này hỗ trợ chuyển đổi nhanh, nhưng vẫn cần kiểm tra dữ liệu dùng chung, session và các phụ thuộc bên ngoài.
- **Canary release:** đưa phiên bản mới đến một tỷ lệ nhỏ lưu lượng hoặc một nhóm người dùng trước, quan sát kết quả rồi mới mở rộng.
- **Feature flag:** tách việc deploy mã khỏi việc bật tính năng. Có thể bật theo nhóm người dùng, khu vực hoặc tỷ lệ lưu lượng và tắt nhanh khi phát hiện vấn đề.

Canary chỉ hữu ích khi đội ngũ quan sát đúng chỉ số. Nếu chỉ so sánh CPU và HTTP 5xx, một lỗi làm giảm tỷ lệ thanh toán thành công có thể bị bỏ sót. Nên xác định trước các chỉ số guardrail như tỷ lệ hoàn thành hành trình, tỷ lệ giao dịch thất bại, độ trễ ở bước quan trọng và tỷ lệ khiếu nại; đồng thời so sánh nhóm canary với nhóm đối chứng trong cùng khoảng thời gian khi có thể.

Không nên mở rộng rollout chỉ vì không có cảnh báo. Việc không có tín hiệu xấu có thể do chưa đủ lưu lượng, chưa đến thời điểm người dùng thực hiện tác vụ hoặc dashboard chưa theo dõi đúng hành vi. Cần xác định mức mẫu và thời gian quan sát phù hợp với đặc điểm của sản phẩm.

## 6. Thay đổi dữ liệu có thể khiến rollback phức tạp

Một phiên bản mới thường đi kèm thay đổi schema, dữ liệu hoặc quy tắc xử lý. Đây là lý do rollback mã nguồn không phải lúc nào cũng khôi phục được trạng thái trước phát hành.

Ví dụ, phiên bản mới thêm một cột bắt buộc và ghi dữ liệu theo định dạng mà phiên bản cũ không hiểu. Nếu chỉ đưa image cũ trở lại, ứng dụng cũ có thể không đọc được dữ liệu đã được ghi bởi phiên bản mới.

Một cách triển khai thường dùng là **expand-and-contract**:

1. **Expand:** mở rộng schema theo hướng tương thích ngược, chẳng hạn thêm cột mới cho phép null hoặc thêm bảng mới mà phiên bản cũ vẫn hoạt động.
2. **Migrate:** chuyển đổi hoặc backfill dữ liệu theo từng đợt, có kiểm tra số lượng và tính nhất quán.
3. **Switch:** triển khai ứng dụng có thể đọc/ghi theo cấu trúc mới, đồng thời theo dõi kết quả.
4. **Contract:** chỉ loại bỏ cấu trúc cũ sau khi xác nhận không còn phiên bản hoặc luồng xử lý nào phụ thuộc vào nó.

Trước khi phát hành, cần xác định rõ cách phục hồi cho từng loại thay đổi:

- Có thể rollback ứng dụng ngay không?
- Schema mới có tương thích với ứng dụng cũ không?
- Dữ liệu đã ghi có thể chuyển ngược an toàn không?
- Có cần snapshot, backup hoặc bản ghi phục hồi không?
- Khi không thể đảo ngược dữ liệu, có thể forward-fix bằng một phiên bản sửa lỗi hay không?

Quyết định rollback phải xét cả trạng thái ứng dụng lẫn trạng thái dữ liệu. Với thay đổi dữ liệu không thể đảo ngược an toàn, tắt feature flag, dừng ghi theo đường mới hoặc triển khai bản sửa tiến về phía trước có thể an toàn hơn việc khôi phục mã cũ một cách máy móc.

## 7. Quy trình đánh giá sau phát hành

Để phân biệt hai loại thành công, đội ngũ nên thống nhất kế hoạch xác minh trước khi bắt đầu rollout.

### Trước khi deploy

- Ghi rõ mục tiêu thay đổi: sửa lỗi, nâng cấp nền tảng, giảm độ trễ hay cải thiện một hành trình nghiệp vụ.
- Xác định phiên bản, môi trường đích, cấu hình và phụ thuộc liên quan.
- Ghi nhận baseline của các chỉ số kỹ thuật và nghiệp vụ trước phát hành.
- Chọn các hành trình quan trọng cần smoke test hoặc end-to-end test.
- Đặt ngưỡng dừng rollout, người chịu trách nhiệm quyết định và phương án rollback/forward-fix.
- Xác minh kế hoạch migration, backup và khả năng tương thích giữa phiên bản cũ với phiên bản mới.

### Trong khi deploy và release

- Xác minh artifact và môi trường đích trước khi đưa phiên bản vào hoạt động.
- Theo dõi tiến trình, readiness, lỗi, độ trễ và tài nguyên.
- Chạy smoke test cho các endpoint và hành trình quan trọng.
- Mở tính năng theo từng nhóm hoặc tỷ lệ lưu lượng nếu chiến lược rollout hỗ trợ.
- So sánh chỉ số của nhóm dùng phiên bản mới với baseline hoặc nhóm đối chứng.
- Dừng mở rộng nếu một guardrail vượt ngưỡng đã thống nhất.

### Sau khi release

- Kiểm tra lại các giao dịch và kết quả nghiệp vụ đại diện.
- Đối soát dữ liệu nếu thay đổi ảnh hưởng đến tiền, trạng thái đơn hàng, quyền truy cập hoặc dữ liệu quan trọng.
- Theo dõi cả chỉ số tức thời và chỉ số cần thời gian tích lũy.
- Phân tích theo phân khúc để phát hiện lỗi chỉ ảnh hưởng một khu vực, loại tài khoản hoặc phương thức thanh toán.
- Ghi lại quyết định tiếp tục, tạm dừng, tắt tính năng, rollback hay forward-fix cùng bằng chứng đi kèm.

Có thể mô hình hóa luồng quyết định như sau:

```mermaid
flowchart TD
    A["Deploy phiên bản mới"] --> B["Xác minh kỹ thuật"]
    B --> C{"Kỹ thuật đạt ngưỡng?"}
    C -- "Không" --> D["Dừng rollout, xử lý hoặc rollback"]
    C -- "Có" --> E["Release theo phạm vi nhỏ"]
    E --> F["Kiểm tra hành trình và chỉ số nghiệp vụ"]
    F --> G{"Kết quả nghiệp vụ đạt mục tiêu và guardrail?"}
    G -- "Không" --> H["Tạm dừng, tắt flag hoặc forward-fix/rollback"]
    G -- "Có" --> I["Mở rộng rollout"]
    I --> J["Theo dõi và xác nhận sau phát hành"]
```

## 8. Diễn giải kết quả và chọn hành động

Có thể dùng ma trận sau để thống nhất cách phản ứng khi hai nhóm tín hiệu cho kết quả khác nhau.

| Kết quả kỹ thuật | Kết quả nghiệp vụ | Cách diễn giải và hành động |
|---|---|---|
| Đạt | Đạt | Tiếp tục mở rộng theo kế hoạch; vẫn theo dõi các guardrail và tác động trễ |
| Không đạt | Chưa rõ hoặc suy giảm | Dừng rollout, khôi phục trạng thái ổn định hoặc xử lý nguyên nhân kỹ thuật |
| Đạt | Không đạt | Tạm dừng mở rộng; kiểm tra logic nghiệp vụ, dữ liệu, cấu hình release và hành trình người dùng |
| Chưa đủ bằng chứng | Chưa đủ bằng chứng | Giữ phạm vi rollout hiện tại; thu thập thêm dữ liệu trước khi kết luận |

Khi kỹ thuật đạt nhưng nghiệp vụ không đạt, không nên mặc định lỗi nằm ở hạ tầng. Hãy lần theo hành trình người dùng, kiểm tra quy tắc nghiệp vụ, cấu hình, dữ liệu và các tích hợp bên ngoài. Nếu tính năng được điều khiển bằng feature flag, tắt flag có thể giảm tác động trong lúc điều tra.

Khi kỹ thuật không đạt, ưu tiên khôi phục độ ổn định và giới hạn phạm vi ảnh hưởng. Việc một vài giao dịch vẫn thành công không đủ để biện minh cho việc tiếp tục rollout nếu các điều kiện vận hành quan trọng đã vượt ngưỡng.

Khi chưa đủ dữ liệu, trạng thái đúng là **chưa thể kết luận**. Không nên chuyển trạng thái này thành thành công chỉ vì pipeline đã kết thúc hoặc chưa có người dùng báo lỗi.

## 9. Đưa tiêu chí thành công vào CI/CD

CI/CD có thể tự động hóa phần lớn việc kiểm tra kỹ thuật và một phần kiểm tra nghiệp vụ. Một pipeline có thể gồm:

1. Build và kiểm tra tính toàn vẹn của artifact.
2. Chạy unit test, integration test và các kiểm tra bảo mật phù hợp.
3. Deploy vào môi trường đích.
4. Chờ readiness và kiểm tra các dependency quan trọng.
5. Chạy smoke test hoặc synthetic test cho hành trình chính.
6. Mở canary hoặc feature flag theo chính sách.
7. Đọc metric và áp dụng ngưỡng guardrail để tiếp tục hoặc dừng rollout.
8. Ghi lại phiên bản, thời điểm, kết quả kiểm tra và quyết định phát hành.

Các bước có thể tự động dừng khi phát hiện lỗi rõ ràng. Tuy nhiên, không phải mọi chỉ số nghiệp vụ đều có thể đánh giá ngay trong pipeline: một thay đổi về tỷ lệ giữ chân người dùng có thể cần nhiều ngày, còn một giao dịch thanh toán có thể kiểm tra trong vài phút. Vì vậy, cần phân biệt **release gate** tức thời với **post-release monitoring** trong một khoảng thời gian đã xác định.

Một báo cáo phát hành hữu ích nên ghi lại:

- Phiên bản và môi trường đã triển khai.
- Phạm vi người dùng hoặc tỷ lệ lưu lượng đã được mở.
- Kết quả kiểm tra kỹ thuật và hành trình nghiệp vụ.
- Baseline, ngưỡng guardrail và cửa sổ quan sát.
- Các bất thường đã phát hiện, phân khúc bị ảnh hưởng và hành động xử lý.
- Người quyết định mở rộng, dừng hoặc phục hồi.

Những thông tin này tạo thành bằng chứng để đội ngũ cải thiện quy trình triển khai ở các lần tiếp theo.

## 10. Checklist đánh giá một lần phát hành

Trước khi tuyên bố một thay đổi đã thành công, hãy kiểm tra:

- [ ] Đúng artifact, commit và môi trường đích.
- [ ] Cấu hình và phụ thuộc hoạt động đúng.
- [ ] Instance sẵn sàng nhận lưu lượng; lỗi và độ trễ nằm trong ngưỡng.
- [ ] Các hành trình người dùng quan trọng đã được kiểm tra đầu-cuối.
- [ ] Kết quả nghiệp vụ và dữ liệu được xác minh bằng bằng chứng phù hợp.
- [ ] Các phân khúc quan trọng không có suy giảm bị che khuất bởi số liệu tổng hợp.
- [ ] Migration và phương án rollback hoặc forward-fix đã được xem xét.
- [ ] Đã quan sát đủ thời gian và lưu lại quyết định sau phát hành.

Một lần triển khai chỉ được xác nhận thành công về kỹ thuật khi phiên bản hoạt động ổn định theo tiêu chí vận hành. Một thay đổi chỉ được xác nhận thành công về nghiệp vụ khi có bằng chứng cho thấy kết quả người dùng và mục tiêu tổ chức được đáp ứng. Theo dõi cả hai lớp giúp đội ngũ tránh nhầm trạng thái “đã deploy” với trạng thái “đã tạo ra giá trị”, đồng thời đưa ra quyết định rollout và phục hồi có căn cứ.

