# Phân biệt Continuous Inspection, Continuous Integration và Continuous Delivery

Continuous Inspection, Continuous Integration và Continuous Delivery thường xuất hiện cùng nhau trong quy trình phát triển phần mềm. Cả ba đều giúp nhóm phát hiện vấn đề sớm và đưa thay đổi tới người dùng một cách ổn định, nhưng chúng giải quyết ba câu hỏi khác nhau:

- **Continuous Integration (CI):** Những thay đổi mới có thể tích hợp vào mã nguồn chung, biên dịch và vượt qua các kiểm thử tự động hay không?
- **Continuous Inspection:** Chất lượng mã nguồn của những thay đổi đó có đáp ứng các quy tắc và ngưỡng chất lượng mà nhóm đã thống nhất hay không?
- **Continuous Delivery (CD):** Phần mềm có luôn ở trạng thái sẵn sàng phát hành và có thể được đưa qua quy trình triển khai một cách lặp lại hay không?

Trong bài này, CD được dùng theo nghĩa **Continuous Delivery**. Một số tài liệu dùng chữ CD cho cả Continuous Delivery và Continuous Deployment; hai khái niệm này có liên quan nhưng mức độ tự động phát hành lên môi trường production khác nhau.

## 1. Continuous Integration (CI) — Tích hợp liên tục

Continuous Integration là thực hành để thành viên nhóm tích hợp thay đổi vào nhánh dùng chung thường xuyên. Mỗi lần đẩy mã hoặc tạo pull request, hệ thống CI tự động thực hiện một chuỗi kiểm tra nhằm phản hồi nhanh xem thay đổi có làm hỏng bản dựng hoặc chức năng hiện có hay không.

Một quy trình CI thường có các bước:

1. Lấy mã nguồn tại commit cần kiểm tra.
2. Cài đặt hoặc khôi phục các dependency.
3. Biên dịch và tạo bản dựng.
4. Chạy unit test, integration test và các kiểm thử tự động phù hợp.
5. Trả kết quả về commit hoặc pull request để người phát triển xử lý.

Ví dụ, một pull request thêm chức năng tính phí. CI có thể biên dịch ứng dụng, chạy kiểm thử cho phép tính mới và chạy một số kiểm thử hồi quy. Nếu biên dịch thất bại hoặc kiểm thử không đạt, nhóm nhận được phản hồi trước khi hợp nhất thay đổi vào nhánh chính.

**Mục tiêu chính của CI** là giữ cho việc tích hợp diễn ra thường xuyên, có thể kiểm chứng và ít rủi ro. Việc tích hợp sớm giúp phát hiện xung đột mã nguồn, lỗi biên dịch và lỗi chức năng gần với thời điểm chúng được tạo ra.

CI có thể chứa bước lint, kiểm tra bảo mật hoặc phân tích chất lượng mã. Tuy nhiên, bản thân CI không quy định đầy đủ chất lượng thiết kế, mức độ trùng lặp hay độ phức tạp mà một dự án phải chấp nhận. Một bản dựng thành công và bộ kiểm thử đạt vẫn có thể đi kèm mã khó bảo trì nếu nhóm chưa đặt ra các kiểm tra chất lượng tương ứng.

## 2. Continuous Inspection — Kiểm tra chất lượng liên tục

Continuous Inspection là thực hành đánh giá chất lượng mã nguồn một cách liên tục trong suốt quá trình phát triển. Việc phân tích thường được kích hoạt khi có commit, pull request hoặc thay đổi trên nhánh chính. Kết quả giúp nhóm biết thay đổi mới có đưa thêm lỗi tiềm ẩn, mã khó bảo trì hoặc suy giảm các chỉ số chất lượng hay không.

Trong phạm vi đánh giá chất lượng mã, hoạt động này thường kết hợp:

- **Rule (quy tắc):** Các điều kiện cụ thể để phát hiện mẫu mã có vấn đề, chẳng hạn xử lý ngoại lệ không phù hợp, biến không được sử dụng hoặc cách gọi API có rủi ro.
- **Quality Profile (hồ sơ chất lượng):** Tập hợp quy tắc được chọn cho một ngôn ngữ hoặc nhóm dự án, có thể kèm mức độ nghiêm trọng và tham số. Profile trả lời câu hỏi *cần kiểm tra những gì và theo cách nào*.
- **Quality Gate (cổng chất lượng):** Tập hợp điều kiện dùng để quyết định kết quả phân tích có đủ tiêu chuẩn đi tiếp hay không. Gate trả lời câu hỏi *kết quả nào được chấp nhận*.
- **Metrics (chỉ số):** Các phép đo giúp theo dõi những khía cạnh như coverage, duplication và complexity.

### Các chỉ số thường gặp

| Chỉ số | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Coverage | Tỷ lệ mã được thực thi bởi bộ kiểm thử, thường xét theo dòng lệnh hoặc nhánh lệnh | Coverage thấp có thể cho thấy còn phần mã chưa được kiểm thử. Coverage cao không tự chứng minh rằng kiểm thử có assertion tốt hoặc bao phủ đúng các trường hợp quan trọng. |
| Duplication | Mức độ mã bị lặp lại theo cách đo của công cụ | Mã lặp khiến một thay đổi nghiệp vụ có thể phải sửa ở nhiều nơi, làm tăng nguy cơ thiếu đồng bộ. Không phải mọi đoạn giống nhau đều cần trích xuất thành abstraction. |
| Complexity | Độ phức tạp của mã hoặc luồng điều khiển, tùy chỉ số mà công cụ sử dụng | Hàm có nhiều nhánh hoặc luồng xử lý phức tạp thường khó hiểu, khó kiểm thử và khó sửa. Nên xem xét cùng ngữ cảnh nghiệp vụ thay vì chỉ tối ưu một con số. |

Công cụ phân tích có thể phân loại phát hiện thành bug, code smell hoặc lỗ hổng bảo mật nếu profile có các quy tắc tương ứng. Tên mức độ nghiêm trọng và cách phân loại có thể khác nhau giữa các công cụ. Nhóm cần hiểu ý nghĩa của từng loại để ưu tiên xử lý đúng mức.

### Quality Profile và Quality Gate khác nhau thế nào?

Hai khái niệm này thường bị nhầm lẫn:

- **Quality Profile xác định nội dung kiểm tra.** Ví dụ: dự án Java bật các quy tắc phát hiện lỗi tiềm ẩn, quy tắc maintainability và quy tắc về cách sử dụng API.
- **Quality Gate xác định điều kiện chấp nhận.** Ví dụ: mã mới không có phát hiện mức nghiêm trọng cao, coverage của mã mới đạt mục tiêu nhóm đặt ra và tỷ lệ duplication của mã mới nằm dưới ngưỡng đã thống nhất.

Một profile có thể tạo ra nhiều phát hiện, nhưng không nhất thiết tất cả đều phải chặn pull request. Gate chọn ra các điều kiện quan trọng để quyết định có cho phép thay đổi đi tiếp hay không. Nhóm nên cấu hình các điều kiện dựa trên rủi ro và đặc thù dự án; các con số như coverage 80% hoặc duplication 3% chỉ là ví dụ tham khảo, không phải chuẩn bắt buộc cho mọi hệ thống.

### Vì sao nên chú ý tới mã mới?

Một hệ thống lâu năm có thể đã tích lũy nhiều vấn đề chất lượng. Nếu yêu cầu toàn bộ mã nguồn phải đạt ngay một ngưỡng cao, nhóm có thể bị chặn bởi khoản nợ kỹ thuật chưa thể xử lý trong một lần.

Một cách triển khai thực tế là đo lường toàn bộ mã nguồn để hiểu hiện trạng, đồng thời đặt Quality Gate tập trung vào **mã mới hoặc phần mã bị thay đổi**. Cách làm này giúp nhóm ngăn chất lượng tiếp tục suy giảm và cải thiện dần các phần cũ theo kế hoạch. Phạm vi “mã mới” và khoảng thời gian tính toán cần được cấu hình nhất quán để các kết quả giữa các lần phân tích có thể so sánh.

Continuous Inspection vì vậy cung cấp bằng chứng về chất lượng mã ở từng thay đổi. Nó hỗ trợ quyết định review và merge, nhưng không thay thế code review, kiểm thử chức năng hoặc đánh giá kiến trúc của con người.

## 3. Continuous Delivery (CD) — Phân phối liên tục

Continuous Delivery là thực hành duy trì phần mềm ở trạng thái có thể phát hành. Sau khi thay đổi được tích hợp và vượt qua các kiểm tra cần thiết, pipeline tự động tạo artifact, kiểm thử artifact và triển khai qua các môi trường như test hoặc staging. Nhóm có thể phát hành phiên bản đã chuẩn bị khi đáp ứng điều kiện nghiệp vụ và vận hành.

Một quy trình Continuous Delivery thường bao gồm:

1. Tạo artifact có phiên bản từ mã nguồn đã được xác minh.
2. Lưu trữ artifact để các môi trường dùng cùng một bản đã tạo.
3. Triển khai tới môi trường kiểm thử hoặc staging.
4. Chạy kiểm thử phù hợp trên artifact và môi trường triển khai.
5. Chuẩn bị cấu hình, theo dõi, phương án khôi phục và bước phê duyệt phát hành nếu cần.
6. Phát hành lên production theo quy trình đã định.

**Mục tiêu chính của Continuous Delivery** là giảm công việc thủ công và rủi ro trong quá trình đưa phần mềm tới môi trường sử dụng. Nhóm có thể phát hành thường xuyên vì mỗi thay đổi đã đi qua một quy trình kiểm chứng và đóng gói có thể lặp lại.

Continuous Delivery không bắt buộc mọi thay đổi phải tự động được đưa lên production ngay khi pipeline thành công. Tổ chức có thể giữ một bước phê duyệt thủ công để lựa chọn thời điểm phát hành.

**Continuous Deployment** là mức tự động hóa cao hơn: khi mọi kiểm tra và điều kiện đều đạt, thay đổi được tự động triển khai lên production mà không cần một quyết định phát hành thủ công riêng. Vì vậy, Continuous Deployment thường được xem là bước tiếp theo của Continuous Delivery, chứ không phải từ đồng nghĩa hoàn toàn.

## 4. So sánh trực tiếp ba thực hành

| Tiêu chí | Continuous Integration | Continuous Inspection | Continuous Delivery |
|---|---|---|---|
| Câu hỏi chính | Thay đổi có tích hợp và vượt qua build/test không? | Chất lượng mã có đáp ứng quy tắc và ngưỡng đã đặt không? | Phần mềm có sẵn sàng phát hành và triển khai không? |
| Trọng tâm | Tích hợp mã và xác minh tính đúng đắn cơ bản | Chất lượng, khả năng bảo trì và các chỉ số mã nguồn | Đóng gói, kiểm thử và triển khai phần mềm |
| Thời điểm | Mỗi lần push, commit hoặc pull request | Mỗi lần có thay đổi cần phân tích; có thể thêm phân tích định kỳ | Sau khi thay đổi vượt qua các điều kiện tích hợp và chất lượng |
| Hoạt động điển hình | Build, unit test, integration test | Phân tích tĩnh, áp dụng profile, đo metrics, đánh giá gate | Tạo artifact, deploy staging, kiểm thử triển khai, phê duyệt release |
| Kết quả | Trạng thái build/test và phản hồi tích hợp | Báo cáo phát hiện, metrics và trạng thái Quality Gate | Artifact có phiên bản và quy trình phát hành có thể lặp lại |
| Vấn đề được phát hiện | Xung đột tích hợp, lỗi biên dịch, kiểm thử thất bại | Bug tiềm ẩn, code smell, coverage thấp, duplication hoặc complexity cao | Lỗi đóng gói, cấu hình, môi trường và quy trình triển khai |

Có thể ghi nhớ vai trò của từng thực hành như sau:

- CI **xác minh việc tích hợp**.
- Continuous Inspection **đánh giá chất lượng mã**.
- Continuous Delivery **chuẩn bị và đưa phần mềm tới trạng thái có thể phát hành**.

Ba thực hành có thể dùng chung một pipeline. Chúng không phải ba sản phẩm hay ba công cụ bắt buộc phải tách riêng.

## 5. Cách ba thực hành phối hợp trong một pipeline

Một luồng phổ biến bắt đầu khi lập trình viên đẩy commit hoặc mở pull request. CI chạy build và kiểm thử; Continuous Inspection phân tích quy tắc và chỉ số chất lượng. Hai nhóm kết quả được tổng hợp thành điều kiện cho phép hợp nhất hoặc phát hành. Khi các điều kiện đạt, pipeline tạo artifact và chuyển qua quy trình phân phối.

```mermaid
flowchart LR
    A["Commit / Pull Request"] --> B["CI: build và tests"]
    A --> C["Inspection: rules và metrics"]
    B --> D{"Build và tests đạt?"}
    C --> E{"Quality Gate đạt?"}
    D --> F{"Cho phép đi tiếp?"}
    E --> F
    F -->|Không| G["Trả phản hồi và sửa mã"]
    F -->|Có| H["Tạo artifact có phiên bản"]
    H --> I["Deploy lên staging"]
    I --> J{"Điều kiện phát hành đạt?"}
    J -->|Có| K["Phát hành production"]
    J -->|Chưa| L["Giữ bản phát hành sẵn sàng"]
```

Sơ đồ thể hiện quan hệ logic; thứ tự và cách chạy song song phụ thuộc vào cấu hình pipeline. Chẳng hạn, phân tích chất lượng và kiểm thử có thể chạy đồng thời để rút ngắn thời gian phản hồi. Quality Gate có thể được kiểm tra ngay trên pull request, trước khi merge.

### Ví dụ: Pull request có kiểm thử đạt nhưng Quality Gate không đạt

Giả sử lập trình viên thêm một hàm tính chiết khấu:

- Ứng dụng biên dịch thành công và các unit test hiện có đều đạt. Các kiểm tra CI này cho kết quả tốt.
- Phân tích Continuous Inspection phát hiện hàm mới có nhiều nhánh xử lý, một đoạn mã bị lặp và coverage của mã mới thấp hơn mục tiêu nhóm đặt ra.
- Quality Gate thất bại vì điều kiện về mã mới chưa đạt. Pull request cần được sửa hoặc được xử lý theo quy trình ngoại lệ đã thống nhất trước khi đi tiếp.
- Sau khi lập trình viên bổ sung kiểm thử và tách phần xử lý lặp hợp lý, phân tích lại cho thấy gate đạt.
- Thay đổi được hợp nhất, artifact được tạo và triển khai lên staging. Khi các kiểm tra phát hành và bước phê duyệt cần thiết hoàn tất, phiên bản có thể được đưa lên production.

Ví dụ này cho thấy build xanh không đồng nghĩa chất lượng mã đã đạt yêu cầu. Ngược lại, Quality Gate đạt cũng không chứng minh toàn bộ chức năng đúng trong mọi tình huống; CI, kiểm thử chuyên sâu và review vẫn có vai trò riêng.

## 6. Cách áp dụng trong nhóm phát triển

Để ba thực hành hỗ trợ nhau, nhóm có thể triển khai theo các bước sau:

1. **Thống nhất tiêu chí chất lượng.** Chọn các quy tắc phù hợp với ngôn ngữ, kiến trúc và rủi ro của dự án. Xác định loại phát hiện nào cần sửa ngay, loại nào chỉ cần theo dõi.
2. **Thiết lập Quality Profile và Quality Gate.** Profile phải phản ánh tiêu chuẩn kiểm tra của nhóm. Gate nên có một số điều kiện có ý nghĩa và đo được, tập trung vào những vấn đề có ảnh hưởng thực tế.
3. **Đưa phân tích vào luồng commit và pull request.** Phản hồi càng gần thời điểm thay đổi được tạo ra thì lập trình viên càng dễ hiểu và sửa nguyên nhân. Cần theo dõi thời gian chạy để các bước kiểm tra không làm pipeline chậm quá mức.
4. **Theo dõi mã mới và hiện trạng tổng thể.** Dùng báo cáo toàn dự án để lập kế hoạch giảm nợ kỹ thuật; dùng điều kiện trên mã mới để ngăn các vấn đề mới tiếp tục tích lũy.
5. **Phân loại và xử lý cảnh báo có bằng chứng.** Kiểm tra ngữ cảnh, mức độ ảnh hưởng và khả năng tái hiện. Ghi nhận false positive hoặc ngoại lệ có lý do, người chịu trách nhiệm và thời hạn xem xét nếu quy trình của nhóm cho phép.
6. **Kết nối gate với quy trình phân phối.** Chỉ tạo hoặc phát hành artifact từ phiên bản đã vượt qua các điều kiện cần thiết. Dùng artifact có phiên bản nhất quán giữa các môi trường để giảm sai khác khi triển khai.
7. **Xem lại xu hướng định kỳ.** Theo dõi coverage, duplication, complexity, số lượng phát hiện mới và thời gian xử lý. Điều chỉnh rule hoặc gate khi có bằng chứng rằng tiêu chí hiện tại quá lỏng, quá chặt hoặc không còn phù hợp.

Không nên tối ưu một chỉ số riêng lẻ bằng cách làm giảm giá trị kỹ thuật của mã. Chẳng hạn, tăng coverage bằng các kiểm thử chỉ chạy qua dòng lệnh mà không xác minh kết quả sẽ tạo ra cảm giác an toàn sai lệch. Tương tự, loại bỏ mọi đoạn mã giống nhau có thể tạo ra abstraction khó hiểu hơn. Metrics có ích khi được đọc cùng code review, kiểm thử và bối cảnh nghiệp vụ.

## 7. Những nhầm lẫn cần tránh

- **“CI đã chạy nên mã chắc chắn tốt.”** CI chủ yếu xác minh khả năng tích hợp và các kiểm tra được cấu hình. Nếu không có phân tích chất lượng phù hợp, mã vẫn có thể khó bảo trì hoặc chứa nhiều cảnh báo.
- **“Continuous Inspection chỉ là chạy lint.”** Lint có thể là một phần của inspection. Hoạt động đánh giá liên tục còn có thể kết hợp nhiều rule, profile, metrics, phân loại cảnh báo và Quality Gate.
- **“Quality Profile và Quality Gate là một.”** Profile chọn quy tắc cần kiểm tra; gate đặt điều kiện chấp nhận dựa trên kết quả.
- **“Coverage cao chứng minh phần mềm không có lỗi.”** Coverage chỉ phản ánh mức độ mã được thực thi theo cách đo đã chọn. Chất lượng dữ liệu kiểm thử và assertion vẫn rất quan trọng.
- **“CD nghĩa là tự động deploy production.”** Continuous Delivery bảo đảm phần mềm sẵn sàng phát hành; bước đưa lên production có thể vẫn cần phê duyệt. Continuous Deployment mới mô tả việc tự động triển khai khi các điều kiện đạt.

## Kết luận

Continuous Integration giúp nhóm tích hợp và kiểm thử thay đổi thường xuyên. Continuous Inspection bổ sung bằng chứng về chất lượng mã thông qua rule, Quality Profile, Quality Gate và các chỉ số như coverage, duplication, complexity. Continuous Delivery sử dụng kết quả đã được xác minh để duy trì artifact và quy trình phát hành ở trạng thái sẵn sàng.

Khi kết hợp đúng cách, nhóm có thể phát hiện lỗi tích hợp sớm, kiểm soát chất lượng của mã mới và phát hành phần mềm với quy trình ổn định, có thể lặp lại.

