# Yêu cầu lý do, chủ sở hữu và thời hạn cho ngoại lệ

Trong kiểm tra chất lượng mã liên tục, nhóm có thể gặp những trường hợp một cảnh báo chưa thể xử lý ngay, một rule chưa phù hợp với một phần mã, hoặc một điều kiện quality gate tạm thời không thể đáp ứng vì ràng buộc kỹ thuật. Ngoại lệ có thể giúp công việc tiếp tục trong khi nhóm xử lý nguyên nhân, nhưng nếu không được quản lý, chúng dễ trở thành lối tắt lâu dài: cảnh báo bị bỏ qua, phạm vi kiểm tra bị thu hẹp và không ai chịu trách nhiệm xem xét lại.

Một ngoại lệ có kiểm soát cần tối thiểu ba thông tin: **lý do có thể kiểm chứng, chủ sở hữu chịu trách nhiệm và thời hạn hoặc điều kiện hết hiệu lực**. Ngoài ra, cần xác định rõ phạm vi, rủi ro còn lại, biện pháp bù đắp, người phê duyệt và bằng chứng liên quan. Ngoại lệ phải có mục tiêu cụ thể, áp dụng hẹp nhất có thể và được rà soát trước khi hết hạn. Khi điều kiện kết thúc đã đạt, nhóm phải loại bỏ ngoại lệ và xác minh lại chất lượng bằng phân tích trên mã hiện tại.

## Ngoại lệ là gì trong quy trình kiểm tra chất lượng?

Ngoại lệ (exception hoặc waiver, tùy cách gọi của công cụ và tổ chức) là quyết định có giới hạn cho phép một finding, rule, metric hoặc điều kiện gate được xử lý khác với chính sách thông thường. Ví dụ:

- Một issue cụ thể được đánh dấu false positive sau khi review chứng minh rule không áp dụng trong ngữ cảnh đó.
- Một vấn đề có thật được chấp nhận rủi ro trong thời gian chờ thay đổi kiến trúc hoặc dependency.
- Một module tạm thời được miễn một điều kiện coverage vì đang chuyển đổi test framework, kèm biện pháp kiểm tra thay thế.
- Một kiểm tra chưa thể chạy do dịch vụ phân tích gián đoạn và được cho phép tiếp tục theo quy trình khẩn cấp đã phê duyệt.
- Một rule chưa phù hợp với một loại mã cụ thể được loại trừ trong phạm vi hẹp trong khi nhóm điều chỉnh cấu hình.

Ngoại lệ không làm cho vấn đề biến mất. Nó chỉ ghi nhận quyết định xử lý trong một phạm vi và khoảng thời gian xác định. Finding vẫn có thể tồn tại; rủi ro vẫn cần được quản lý; và nhóm vẫn phải có kế hoạch xử lý hoặc đánh giá lại.

Một ngoại lệ tốt trả lời được các câu hỏi: vấn đề gì đang được miễn hoặc xử lý khác đi, vì sao cần quyết định này, phần nào bị ảnh hưởng, ai chịu trách nhiệm, rủi ro còn lại được kiểm soát thế nào, ai phê duyệt và khi nào quyết định phải được xem xét lại.

## Phân biệt ngoại lệ với false positive, won’t fix và thay đổi baseline

Các trạng thái này có thể cùng xuất hiện trong workflow nhưng không có cùng ý nghĩa. Nếu dùng nhầm, báo cáo sẽ phản ánh sai chất lượng và lịch sử quyết định.

| Khái niệm | Ý nghĩa | Bằng chứng cần có |
|---|---|---|
| False positive | Cảnh báo không đúng trong ngữ cảnh đã xác minh | Ngữ cảnh mã, hợp đồng dữ liệu hoặc kiểm soát chứng minh rule không áp dụng |
| Won’t fix / accepted risk | Vấn đề là có thật nhưng được quyết định chưa sửa hoặc chấp nhận rủi ro | Lý do, tác động, người có thẩm quyền chấp nhận và biện pháp giảm thiểu |
| Exception / waiver | Quyết định có giới hạn cho phép một điều kiện được xử lý khác chính sách | Phạm vi, lý do, owner, approver, thời hạn và điều kiện kết thúc |
| Baseline change | Thay đổi mốc so sánh để xác định mã mới và mã cũ | Mốc cũ/mới, lý do, thời điểm, tác động đến metric và người phê duyệt |
| Rule/profile change | Thay đổi rule hoặc cách áp dụng rule trong profile | Phiên bản, phạm vi, lý do và kết quả thử nghiệm |

False positive là kết luận về tính đúng đắn của cảnh báo. Won’t fix là quyết định về việc chưa sửa một vấn đề có thật. Exception là cơ chế quản trị để giới hạn tác động của một quyết định. Baseline change thay đổi cách xác định new code; nó không tự giải quyết issue và không nên được dùng để làm cảnh báo cũ biến mất khỏi backlog.

Ví dụ, nếu scanner cảnh báo một lời gọi API nhưng review xác minh dữ liệu đã được kiểm soát theo hợp đồng rõ ràng, nhóm có thể ghi false positive cho issue cụ thể. Nếu cảnh báo phản ánh một dependency có lỗ hổng nhưng chưa thể nâng cấp trong tuần này, đó là vấn đề thật cần accepted risk/waiver có thời hạn. Nếu nhóm thay baseline để bắt đầu một giai đoạn đo mới, cần ghi nhận thay đổi baseline riêng; không gọi đó là ngoại lệ xử lý vulnerability.

## Vì sao mọi ngoại lệ cần lý do, owner và thời hạn?

### Lý do giúp người khác đánh giá lại quyết định

Một ghi chú như “bỏ qua do không quan trọng” không cho biết ai đã xác minh, vấn đề nào được đánh giá và rủi ro nào được chấp nhận. Lý do cần mô tả sự kiện hoặc ràng buộc cụ thể, gắn với bằng chứng để reviewer khác có thể hiểu và kiểm tra.

Lý do rõ giúp tránh các trường hợp:

- Ngoại lệ được sao chép sang module khác dù ngữ cảnh khác nhau.
- Người xử lý mới không biết vì sao cảnh báo bị bỏ qua.
- Cấu hình loại trừ vẫn còn sau khi nguyên nhân ban đầu đã hết.
- Một quyết định tạm thời bị hiểu nhầm thành chính sách chung.
- Nhóm không thể phân biệt rủi ro đã được chấp nhận với cảnh báo không đúng.

### Owner bảo đảm ngoại lệ không bị bỏ quên

Owner (chủ sở hữu) là người hoặc nhóm chịu trách nhiệm theo dõi ngoại lệ từ lúc tạo đến khi kết thúc. Owner không nhất thiết là người trực tiếp sửa mã, nhưng phải biết trạng thái, nhắc việc cần làm, cập nhật bằng chứng và bảo đảm ngoại lệ được xem xét đúng hạn.

Nếu không có owner, ngoại lệ dễ tồn tại vô thời hạn. Người tạo PR có thể rời nhóm, module có thể chuyển chủ sở hữu hoặc ticket gốc có thể bị đóng mà cấu hình miễn trừ vẫn còn. Owner giúp duy trì trách nhiệm xuyên suốt các thay đổi nhân sự và release.

### Thời hạn ngăn ngoại lệ tạm thời trở thành vĩnh viễn

Thời hạn (expiry date) hoặc điều kiện hết hiệu lực xác định khi nào ngoại lệ phải được xem xét, gia hạn hoặc gỡ bỏ. Một ngoại lệ không có ngày rà soát có xu hướng tồn tại lâu hơn dự định.

Thời hạn cần gắn với khả năng giải quyết thực tế. Ví dụ, miễn trừ tạm thời trong lúc chờ nâng dependency có thể hết hạn khi bản nâng cấp được triển khai hoặc vào ngày review đã định. Không nên chọn một ngày quá xa chỉ để tránh phải theo dõi, cũng không nên đặt ngày ngắn tùy tiện mà không có người xử lý.

Thời hạn không tự động chứng minh vấn đề đã được sửa. Khi đến hạn, hệ thống cần yêu cầu review, gỡ ngoại lệ hoặc gia hạn có phê duyệt. Nếu chính sách quy định fail closed, ngoại lệ hết hạn mà chưa được gia hạn phải ngừng có hiệu lực và gate trở lại hành vi bình thường.

## Các trường thông tin tối thiểu của hồ sơ ngoại lệ

Một hồ sơ ngoại lệ cần đủ dữ liệu để truy vết quyết định và vận hành việc rà soát. Có thể dùng ticket, hệ thống quản lý finding, file cấu hình được review hoặc công cụ governance; hình thức lưu trữ không quan trọng bằng tính đầy đủ và khả năng liên kết.

| Trường | Nội dung cần ghi | Ví dụ |
|---|---|---|
| Exception ID | Mã định danh duy nhất | `EXC-2026-014` |
| Đối tượng | Issue ID, rule, metric, gate condition hoặc bước scan liên quan | `VULN-218`, rule SQL injection |
| Phạm vi | Repository, module, file, issue hoặc nhánh cụ thể | `billing-api`, một issue trong `PaymentRepository.java` |
| Lý do | Sự kiện, ràng buộc hoặc bằng chứng khiến cần ngoại lệ | API upstream chưa có bản vá tương thích; đang triển khai phiên bản thay thế |
| Bản chất quyết định | False positive, accepted risk, temporary waiver hay N/A có kiểm soát | Accepted risk trong thời gian chuyển đổi |
| Rủi ro còn lại | Tác động có thể xảy ra và mức phơi nhiễm | Luồng chỉ gọi nội bộ nhưng vẫn xử lý dữ liệu thanh toán |
| Biện pháp bù đắp | Kiểm soát tạm thời trong thời gian ngoại lệ | Giới hạn quyền gọi, giám sát log và kiểm tra thủ công |
| Owner | Người/nhóm chịu trách nhiệm theo dõi và đóng ngoại lệ | Nhóm Billing Platform |
| Approver | Người có thẩm quyền chấp nhận tác động | Security owner hoặc quality owner theo chính sách |
| Ngày tạo | Thời điểm ngoại lệ bắt đầu | Ngày phê duyệt |
| Ngày hết hạn | Ngày phải rà soát hoặc gỡ bỏ | 2026-12-20 |
| Điều kiện kết thúc | Sự kiện làm ngoại lệ không còn cần thiết | Nâng dependency lên phiên bản đã vá và xác minh scan |
| Bằng chứng | Liên kết đến PR, log, review, ticket và kết quả kiểm tra | PR nâng cấp, báo cáo scanner, biên bản review |
| Trạng thái | Requested, approved, active, expired, revoked hoặc closed | Active |

Không phải mọi công cụ đều có đủ trường này. Nếu nền tảng chỉ hỗ trợ một số thuộc tính, nhóm có thể liên kết đến hồ sơ quản trị bổ sung. Tuy nhiên, không nên chỉ ghi chú tự do ở một nơi không thể tìm kiếm hoặc không được rà soát.

## Viết lý do ngoại lệ có thể kiểm chứng

Lý do nên mô tả sự thật có thể kiểm tra, không chỉ ghi kết luận. Một lý do tốt thường gồm bốn phần:

1. **Vấn đề cụ thể:** cảnh báo hoặc điều kiện nào đang được xử lý khác đi?
2. **Bối cảnh:** điều kiện kỹ thuật hoặc nghiệp vụ nào khiến cách xử lý thông thường chưa thực hiện được?
3. **Bằng chứng:** log, test, hợp đồng API, tài liệu nhà cung cấp, review hoặc kết quả phân tích nào hỗ trợ quyết định?
4. **Kế hoạch:** nhóm sẽ làm gì để giảm rủi ro hoặc loại bỏ nguyên nhân?

Ví dụ chưa đủ:

```text
Reason: False positive, safe to ignore.
```

Ví dụ tốt hơn:

```text
Reason: The scanner flags the file path passed to the export routine.
The path is selected from a server-side allowlist and resolved under the
configured export root before the file is opened. The PR adds tests for
unknown names and path traversal attempts. Review evidence: PR-4821 and
Security Review SR-109. Recheck if the input source or export-root logic changes.
```

Ví dụ thứ hai nêu vị trí, kiểm soát hiện có, test và điều kiện cần đánh giá lại. Người review vẫn cần kiểm tra bằng chứng thực tế trước khi chấp thuận; nội dung mẫu không tự chứng minh hệ thống an toàn.

Tránh các lý do chung chung như “legacy”, “đã biết”, “sẽ sửa sau”, “không ảnh hưởng” hoặc “công cụ báo sai” nếu không có giải thích. Nếu chưa xác định được nguyên nhân, hãy ghi rõ điều gì còn chưa biết và tạo việc điều tra; không dùng sự không chắc chắn làm căn cứ miễn trừ dài hạn.

## Chọn owner và approver phù hợp

Owner và approver có vai trò khác nhau:

- **Owner:** theo dõi công việc, cập nhật trạng thái, chuẩn bị bằng chứng, nhắc thời hạn và phối hợp gỡ ngoại lệ.
- **Approver:** đánh giá lý do, phạm vi, rủi ro và biện pháp bù đắp; quyết định có chấp nhận ngoại lệ theo thẩm quyền hay không.

Trong dự án nhỏ, một người có thể đảm nhiệm cả hai vai trò nếu chính sách cho phép. Với ngoại lệ có rủi ro bảo mật hoặc ảnh hưởng rộng, nên có review độc lập từ người chịu trách nhiệm bảo mật, chất lượng hoặc vận hành. Người tạo PR không nên tự phê duyệt ngoại lệ làm giảm một kiểm soát bắt buộc nếu quy định yêu cầu người khác chấp thuận.

Owner nên là cá nhân hoặc nhóm có khả năng tác động đến khu vực mã và có trách nhiệm rõ. Không nên gán owner là “team chung” mà không có kênh liên hệ hoặc người tiếp nhận. Khi owner rời nhóm hoặc đổi vai trò, cần chuyển giao quyền sở hữu trước khi ngoại lệ tiếp tục có hiệu lực.

## Đặt thời hạn và điều kiện hết hiệu lực

Ngày hết hạn là mốc rà soát bắt buộc, còn điều kiện kết thúc mô tả bằng chứng để gỡ ngoại lệ. Hai thông tin này bổ sung cho nhau.

### Thời hạn theo ngày

Dùng ngày cụ thể khi công việc có mốc dự kiến, chẳng hạn thời gian chờ bản phát hành dependency, đợt nâng cấp framework hoặc thời điểm kết thúc một giai đoạn chuyển đổi. Ngày phải đủ gần để người chịu trách nhiệm xem xét, nhưng hợp lý với chu kỳ triển khai.

### Thời hạn theo sự kiện

Một số ngoại lệ nên kết thúc khi sự kiện xảy ra, ví dụ:

- Dependency đã được nâng lên phiên bản có bản vá.
- Module đã chuyển sang test framework mới.
- Scanner đã hỗ trợ cú pháp trước đây chưa nhận diện.
- Bản sửa đã được hợp nhất và phân tích lại thành công.
- Dịch vụ phân tích đã phục hồi và report của commit hiện tại đã được nhập.

Ngay cả khi có điều kiện theo sự kiện, nên đặt ngày rà soát tối đa để ngoại lệ không bị treo nếu sự kiện không bao giờ xảy ra. “Khi có thời gian” không phải là điều kiện kết thúc đủ rõ.

### Gia hạn phải là quyết định mới

Nếu chưa thể gỡ ngoại lệ khi đến hạn, owner cần trình bày trạng thái mới, lý do chậm, rủi ro hiện tại và kế hoạch tiếp theo. Approver xem xét lại và ghi ngày hết hạn mới. Không nên tự động kéo dài vô hạn hoặc gia hạn chỉ bằng cách cập nhật ngày mà không đánh giá lại bằng chứng.

### Ngoại lệ hết hạn phải có hành vi rõ ràng

Tùy chính sách, khi hết hạn hệ thống có thể:

- Gỡ miễn trừ và để finding/điều kiện gate hoạt động lại.
- Chuyển ngoại lệ sang `expired` và yêu cầu review trước khi merge.
- Chặn pipeline hoặc yêu cầu phê duyệt khẩn cấp mới.
- Tạo thông báo cho owner và approver trong một khoảng nhắc trước hạn.

Điều quan trọng là hết hạn không được âm thầm biến thành miễn trừ vĩnh viễn. Nếu công cụ không hỗ trợ expiry tự động, nhóm cần một cơ chế theo dõi bên ngoài và kiểm tra định kỳ để gỡ cấu hình đúng lúc.

## Giới hạn phạm vi ở mức nhỏ nhất

Một ngoại lệ càng rộng thì càng có khả năng che những vấn đề không liên quan. Nếu chỉ một issue cụ thể là false positive, hãy xử lý issue đó thay vì tắt rule trên toàn repository. Nếu chỉ một thư mục mã sinh cần được miễn coverage, không loại toàn bộ module có cả mã nghiệp vụ.

Các mức phạm vi thường gặp, từ hẹp đến rộng:

1. Một issue hoặc một vị trí mã cụ thể.
2. Một file hoặc một thành phần có owner rõ.
3. Một rule trên một tập file được xác định chính xác.
4. Một metric hoặc điều kiện gate cho một module.
5. Một module hoặc repository.
6. Toàn bộ profile hoặc tổ chức.

Chỉ chọn phạm vi rộng hơn khi có lý do kỹ thuật chứng minh các phạm vi hẹp không đủ. Ngoại lệ toàn repository hoặc toàn profile cần review nghiêm ngặt hơn, vì nó có thể ảnh hưởng nhiều nhóm và làm giảm khả năng phát hiện vấn đề mới.

Khi dùng pattern đường dẫn, cần kiểm tra danh sách file thực tế được khớp. Cấu trúc repository có thể thay đổi, khiến pattern vốn hẹp trở nên rộng. Mỗi thay đổi thư mục hoặc thêm module cần được xem xét cùng cấu hình ngoại lệ liên quan.

## Đánh giá rủi ro và biện pháp bù đắp

Trước khi phê duyệt, approver cần hiểu rủi ro còn lại trong khoảng thời gian ngoại lệ có hiệu lực. Không nên chỉ hỏi “có lý do không?” mà cần hỏi “nếu vấn đề xảy ra trong lúc chờ, điều gì có thể bị ảnh hưởng và nhóm kiểm soát ra sao?”.

Đánh giá có thể xem xét:

- Mức độ nghiêm trọng của vấn đề nếu đúng.
- Khả năng xảy ra hoặc khai thác trong môi trường hiện tại.
- Mức phơi nhiễm và quyền cần có.
- Dữ liệu, người dùng, dịch vụ hoặc quy trình nghiệp vụ bị ảnh hưởng.
- Phạm vi mã và các đường gọi liên quan.
- Thời gian ngoại lệ có hiệu lực.
- Khả năng phát hiện sự cố và phục hồi.
- Chi phí và tính khả thi của biện pháp bù đắp.

Biện pháp bù đắp cần giảm rủi ro thực tế trong thời gian chờ. Ví dụ, nếu chưa thể nâng một dependency có lỗ hổng, có thể giới hạn endpoint sử dụng tính năng bị ảnh hưởng, tắt đường gọi không cần thiết, tăng giám sát hoặc triển khai một lớp kiểm soát bổ sung. Biện pháp phải được kiểm tra và có owner; chỉ ghi “cẩn thận khi dùng” không phải kiểm soát có thể xác minh.

Với ngoại lệ bảo mật nghiêm trọng, quy trình chấp nhận rủi ro của tổ chức có thể yêu cầu approver chuyên trách. Không nên dùng một phê duyệt kỹ thuật thông thường để thay thế quyết định chấp nhận rủi ro bảo mật.

## Vòng đời quản lý ngoại lệ

Một vòng đời rõ ràng giúp ngoại lệ được tạo, xem xét, theo dõi và đóng theo cùng quy tắc.

```mermaid
flowchart TD
    A[Phát hiện vấn đề cần ngoại lệ] --> B[Tạo hồ sơ và thu thập bằng chứng]
    B --> C[Xác định phạm vi, rủi ro và biện pháp bù đắp]
    C --> D[Gán owner và approver]
    D --> E{Được phê duyệt?}
    E -->|Không| F[Sửa vấn đề hoặc điều chỉnh đề xuất]
    F --> B
    E -->|Có| G[Kích hoạt ngoại lệ có thời hạn]
    G --> H[Theo dõi owner, trạng thái và ngày hết hạn]
    H --> I{Đã đạt điều kiện kết thúc?}
    I -->|Có| J[Gỡ ngoại lệ và chạy lại phân tích]
    I -->|Chưa, còn hạn| K[Cập nhật tiến độ và tiếp tục kiểm soát]
    K --> H
    I -->|Hết hạn| L[Review lại hoặc chuyển expired]
    L --> M{Gia hạn được phê duyệt?}
    M -->|Có| G
    M -->|Không| N[Khôi phục kiểm soát bình thường hoặc chặn theo policy]
    J --> O[Đóng hồ sơ với bằng chứng]
```

### 1. Đề xuất ngoại lệ

Người đề xuất xác định finding hoặc điều kiện gate, mô tả lý do, phạm vi, rủi ro và thời gian cần ngoại lệ. Nếu chưa đủ dữ liệu để kết luận, tạo công việc điều tra trước khi đề xuất miễn trừ.

### 2. Review bằng chứng và phạm vi

Reviewer kiểm tra issue, rule, source, log, test, dependency hoặc report liên quan. Xác minh phạm vi có nhỏ nhất có thể và không loại bỏ những kiểm tra khác vẫn có giá trị.

### 3. Đánh giá và phê duyệt

Approver đánh giá mức rủi ro còn lại, biện pháp bù đắp, owner và thời hạn. Quyết định cần được ghi lại; trao đổi miệng hoặc phản hồi trong chat không thay thế hồ sơ có thể truy vết.

### 4. Kích hoạt và theo dõi

Sau phê duyệt, ngoại lệ được cấu hình đúng phạm vi và ngày hết hạn. Owner theo dõi tiến độ, cập nhật bằng chứng và báo sớm nếu điều kiện hoặc mức rủi ro thay đổi.

### 5. Rà soát trước hạn

Trước khi hết hạn, owner xác định có thể gỡ ngoại lệ hay cần gia hạn. Nếu gia hạn, phải cập nhật lý do và đánh giá rủi ro hiện tại; không chỉ sao chép nội dung cũ.

### 6. Gỡ và xác minh

Khi nguyên nhân đã được xử lý, gỡ cấu hình ngoại lệ, chạy lại phân tích trên đúng commit và xác minh điều kiện gate hoạt động bình thường. Lưu bằng chứng trước/sau và đóng hồ sơ.

## Ví dụ hồ sơ ngoại lệ dạng YAML

Định dạng dưới đây là ví dụ minh họa cho hệ thống quản lý nội bộ; tên trường cần điều chỉnh theo công cụ thực tế.

```yaml
id: EXC-2026-014
type: accepted-risk
target:
  repository: commerce-platform
  module: billing-api
  issue: VULN-218
scope:
  files:
    - src/main/java/com/example/billing/LegacyXmlAdapter.java
  rule: insecure-xml-parser
reason: >-
  The upstream library fix is not compatible with the current runtime.
  A migration is planned and the affected endpoint is restricted while
  the replacement is being implemented.
risk:
  impact: High
  exposure: Internal service; authenticated callers only
compensating_controls:
  - Restrict access to the affected endpoint
  - Reject external entity declarations at the gateway
  - Monitor requests and parser errors
owner: billing-platform-team
approver: application-security-owner
created_at: 2026-12-01
expires_at: 2026-12-20
exit_criteria:
  - Upgrade to the patched parser
  - Run security regression tests
  - Confirm the scanner finding is resolved
evidence:
  - PR-4821
  - SEC-109
status: approved
```

Hồ sơ mẫu thể hiện một ngoại lệ có phạm vi file cụ thể, lý do, rủi ro, biện pháp bù đắp, owner, approver và ngày hết hạn. Giá trị trong ví dụ không phải khuyến nghị về thời gian hay mức rủi ro cho mọi dự án.

## Tích hợp theo dõi ngoại lệ với commit, PR và CI

Ngoại lệ cần liên kết với thay đổi và kết quả phân tích để reviewer biết vì sao gate cho phép tiếp tục. Một quy trình PR có thể yêu cầu:

1. PR tham chiếu Exception ID nếu thay đổi phụ thuộc vào ngoại lệ đang hoạt động.
2. CI xác minh ngoại lệ tồn tại, đã được phê duyệt, chưa hết hạn và phạm vi khớp với issue hiện tại.
3. Nếu ngoại lệ không hợp lệ hoặc hết hạn, điều kiện gate trở lại chính sách bình thường.
4. Báo cáo PR hiển thị ngoại lệ đã áp dụng, owner và thời hạn để reviewer nhận biết.
5. Khi bản sửa được đưa vào, CI chạy lại phân tích để xác nhận finding đã hết.
6. Owner hoặc automation cập nhật trạng thái và gỡ cấu hình miễn trừ.

Nếu công cụ không hỗ trợ xác minh expiry tự động, có thể dùng kiểm tra cấu hình trong pipeline hoặc lịch rà soát định kỳ. Dù dùng cách nào, kết quả phải minh bạch: PR đang được đánh giá theo chính sách thông thường hay đang dùng một ngoại lệ đã phê duyệt.

### Không để ngoại lệ che issue mới cùng loại

Một ngoại lệ cho một issue cụ thể không nên tự động miễn trừ mọi issue mới do cùng rule phát hiện. Ví dụ, một false positive ở `LegacyXmlAdapter.java` không có nghĩa mọi file dùng XML parser đều an toàn. Cần giữ phạm vi hẹp và kiểm tra các phát hiện mới độc lập.

Nếu ngoại lệ áp dụng ở cấp rule hoặc module, cần đánh giá nguy cơ che các vấn đề mới và có biện pháp thay thế phù hợp. Với rule bảo mật quan trọng, việc tắt rule trên diện rộng cần có lý do mạnh, phê duyệt đúng thẩm quyền và thời hạn ngắn.

## Rà soát ngoại lệ định kỳ

Không nên chỉ chờ đến ngày hết hạn mới kiểm tra. Bối cảnh có thể thay đổi trước thời điểm đó: dependency đã có bản vá, module đã chuyển owner, endpoint được mở ra bên ngoài hoặc scanner đã hỗ trợ cách phân tích mới.

Trong mỗi kỳ review, kiểm tra:

- Lý do ban đầu còn đúng không?
- Finding hoặc điều kiện gate còn tồn tại không?
- Phạm vi ngoại lệ có còn hẹp và chính xác không?
- Rủi ro và mức phơi nhiễm có thay đổi không?
- Biện pháp bù đắp có đang hoạt động và có bằng chứng không?
- Owner còn chịu trách nhiệm và có năng lực xử lý không?
- Điều kiện kết thúc có thể đạt được không?
- Có cần gỡ, gia hạn, thu hẹp hoặc mở rộng ngoại lệ không?
- Việc mở rộng có cần một phê duyệt mới không?

Nên ưu tiên rà soát ngoại lệ bảo mật, ngoại lệ gate bắt buộc, ngoại lệ phạm vi rộng và ngoại lệ quá hạn trước. Ngoại lệ ít rủi ro vẫn cần được kiểm tra theo lịch đã thống nhất.

## Theo dõi chất lượng danh mục ngoại lệ

Số lượng ngoại lệ không tự nói lên quy trình tốt hay xấu. Một đợt nâng cấp công cụ có thể tạo một số ngoại lệ tạm thời hợp lý; nhưng số ngoại lệ tăng liên tục, không có owner hoặc kéo dài qua nhiều kỳ có thể cho thấy rule/profile chưa phù hợp hoặc nợ kỹ thuật không được xử lý.

Các chỉ số quản trị có thể theo dõi:

| Chỉ số | Câu hỏi quản trị |
|---|---|
| Ngoại lệ đang hoạt động | Hiện có bao nhiêu kiểm soát đang được áp dụng khác chính sách? |
| Ngoại lệ theo loại và mức rủi ro | Rủi ro nào thường xuyên cần miễn trừ? |
| Ngoại lệ không có owner | Có quyết định nào không ai theo dõi? |
| Ngoại lệ sắp hết hạn | Nhóm nào cần hành động trước mốc nào? |
| Ngoại lệ quá hạn | Có miễn trừ nào vẫn còn hiệu lực sau ngày review? |
| Thời gian tồn tại trung vị | Ngoại lệ thường kéo dài bao lâu trước khi được đóng? |
| Tỷ lệ gia hạn | Có nguyên nhân nào liên tục không được xử lý? |
| Tỷ lệ gỡ đúng hạn | Nhóm có loại bỏ ngoại lệ khi điều kiện kết thúc đạt không? |
| Ngoại lệ tái diễn | Cùng rule/module có thường xuyên cần miễn trừ không? |
| Tỷ lệ có đủ bằng chứng | Quyết định có thể được review độc lập không? |

Khi nhiều ngoại lệ tập trung vào cùng một rule, hãy điều tra chất lượng rule, cấu hình profile, framework hoặc pattern mã. Nếu ngoại lệ tập trung ở một module, có thể cần cải thiện kiến trúc, test hoặc hỗ trợ nhóm sở hữu. Không nên đặt mục tiêu đơn giản là giảm số ngoại lệ bằng cách từ chối mọi đề xuất; mục tiêu là kiểm soát rủi ro và xử lý nguyên nhân.

## Các tình huống thường gặp

### False positive đã được xác minh

Scanner cảnh báo một API xử lý dữ liệu nhạy cảm. Review xác định dữ liệu đã được mã hóa ở tầng trước theo hợp đồng được kiểm tra bằng test, và rule không nhận diện được wrapper nội bộ. Nhóm có thể đánh dấu issue cụ thể false positive, lưu bằng chứng và người review. Nếu cần ngoại lệ cấu hình, áp dụng đúng issue hoặc pattern hẹp và theo dõi khi wrapper thay đổi.

### Dependency chưa thể nâng cấp ngay

Một dependency có lỗ hổng đã được xác nhận nhưng bản vá chưa tương thích với runtime hiện tại. Nhóm đánh giá mức phơi nhiễm, biện pháp giảm thiểu, kế hoạch nâng cấp và ngày review. Approver có thẩm quyền chấp nhận rủi ro trong thời gian giới hạn. Khi bản vá tương thích, owner nâng cấp, chạy test bảo mật và gỡ ngoại lệ.

### Coverage chưa thể đo trong module đang chuyển đổi

Module đang thay test runner nên coverage report tạm thời không được tạo. Đây là thiếu bằng chứng, không phải coverage bằng 0 và cũng không tự động là N/A. Nếu tổ chức cho phép một ngoại lệ ngắn hạn, hồ sơ phải nêu module, PR, lý do chuyển đổi, kiểm tra thay thế, owner và mốc bật lại coverage. Không nên áp dụng ngoại lệ cho module khác hoặc kéo dài qua nhiều release mà không review.

### Rule chưa hỗ trợ framework mới

Một rule chưa hiểu annotation hoặc API của framework vừa được nâng cấp. Nhóm có thể tạm thời giới hạn rule ở phạm vi bị ảnh hưởng, nhưng cần kiểm tra bằng corpus, tạo test cho pattern mới và cập nhật rule/profile. Ngoại lệ phải hết hiệu lực khi analyzer hỗ trợ phiên bản framework hoặc khi cấu hình thay thế được triển khai.

### Baseline được điều chỉnh

Nhóm muốn bắt đầu một giai đoạn đo new code mới nên thay baseline theo quy trình quản lý cấu hình. Đây không phải lý do để miễn issue cụ thể. Cần lưu mốc cũ, mốc mới, lý do, ảnh hưởng đến số issue và người phê duyệt; backlog issue tồn đọng vẫn phải được quản lý.

## Những sai lầm cần tránh

- **Lý do chỉ ghi “đã biết”:** không có bằng chứng để người khác đánh giá quyết định.
- **Không có owner:** ngoại lệ bị bỏ quên khi người tạo PR chuyển nhóm hoặc rời dự án.
- **Không có thời hạn:** workaround tạm thời trở thành chính sách lâu dài.
- **Owner đồng nghĩa với approver trong mọi trường hợp:** thiếu review độc lập cho ngoại lệ rủi ro cao.
- **Phạm vi quá rộng:** một issue cụ thể khiến cả rule hoặc module bị tắt.
- **Dùng false positive cho vấn đề có thật:** làm sai lệch dữ liệu và che rủi ro.
- **Gia hạn tự động:** quyết định cũ tiếp tục có hiệu lực dù bối cảnh đã thay đổi.
- **Hết hạn nhưng vẫn miễn trừ:** gate không trở lại chính sách thông thường.
- **Không có biện pháp bù đắp:** rủi ro tồn tại trong thời gian chờ mà không được kiểm soát.
- **Không gỡ cấu hình sau khi sửa:** issue đã được khắc phục nhưng rule vẫn bị bỏ qua.
- **Dùng baseline change để xóa nợ cũ:** làm số liệu đẹp hơn mà không giải quyết nguyên nhân.
- **Không lưu bằng chứng phê duyệt:** không thể truy vết ai đã chấp nhận rủi ro và trên cơ sở nào.
- **Đếm ngoại lệ mà không phân tích nguyên nhân:** bỏ lỡ vấn đề lặp lại trong rule, profile hoặc module.

## Checklist trước khi phê duyệt ngoại lệ

- [ ] Đối tượng và điều kiện gate/rule bị ảnh hưởng được xác định cụ thể.
- [ ] Lý do nêu bối cảnh và bằng chứng có thể kiểm chứng.
- [ ] Đã phân biệt false positive, accepted risk, waiver và baseline change.
- [ ] Phạm vi ngoại lệ là nhỏ nhất có thể và đã kiểm tra danh sách file/issue bị ảnh hưởng.
- [ ] Rủi ro còn lại và tác động đến người dùng, dữ liệu hoặc vận hành được đánh giá.
- [ ] Có biện pháp bù đắp thực tế và người chịu trách nhiệm kiểm tra.
- [ ] Có owner rõ ràng và approver đúng thẩm quyền.
- [ ] Có ngày hết hạn hoặc điều kiện kết thúc cùng mốc review tối đa.
- [ ] Có quy tắc xử lý khi hết hạn và quy trình gia hạn.
- [ ] Có liên kết tới PR, ticket, log, test hoặc báo cáo hỗ trợ quyết định.
- [ ] Ngoại lệ không tự động che các issue mới cùng rule ngoài phạm vi được duyệt.
- [ ] Có kế hoạch gỡ cấu hình và xác minh lại sau khi nguyên nhân được xử lý.

## Checklist rà soát và đóng ngoại lệ

- [ ] Lý do ban đầu và rủi ro hiện tại đã được xem xét lại.
- [ ] Owner vẫn hợp lệ và đã cập nhật tiến độ.
- [ ] Điều kiện kết thúc đã đạt hoặc có lý do gia hạn được phê duyệt.
- [ ] Biện pháp bù đắp còn hoạt động trong toàn bộ thời gian ngoại lệ.
- [ ] Cấu hình miễn trừ được gỡ hoặc thu hẹp đúng phạm vi.
- [ ] Scanner và quality gate đã chạy lại trên đúng commit.
- [ ] Kết quả xác minh không còn phụ thuộc vào ngoại lệ đã hết hiệu lực.
- [ ] Hồ sơ lưu commit, PR, báo cáo trước/sau và quyết định đóng.
- [ ] Dashboard cập nhật trạng thái và thời gian tồn tại của ngoại lệ.

## Kết luận

Ngoại lệ là quyết định có giới hạn để xử lý một tình huống mà chính sách chất lượng thông thường chưa thể áp dụng trực tiếp. Nó cần lý do có thể kiểm chứng, phạm vi hẹp, owner chịu trách nhiệm, approver phù hợp, biện pháp bù đắp và thời hạn hoặc điều kiện kết thúc rõ ràng. False positive, accepted risk, thay đổi rule và thay đổi baseline phải được phân biệt vì chúng có ý nghĩa khác nhau. Khi ngoại lệ được theo dõi trong commit, PR và CI, được rà soát trước hạn, gia hạn bằng quyết định mới và gỡ sau khi có bằng chứng khắc phục, nhóm có thể duy trì tiến độ mà vẫn giữ tính minh bạch và khả năng truy vết của quality gate.
