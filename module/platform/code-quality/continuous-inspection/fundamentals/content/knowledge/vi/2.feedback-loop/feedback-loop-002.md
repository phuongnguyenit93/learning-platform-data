# Kiểm tra trong IDE, trước commit, trong pull request và sau merge

Đánh giá chất lượng mã liên tục có hiệu quả khi phản hồi xuất hiện đúng lúc người viết còn nhớ rõ thay đổi của mình. Một cảnh báo ngay trong IDE thường dễ xử lý hơn cảnh báo xuất hiện vài ngày sau khi pull request (PR) đã được review. Một quality gate chạy trên CI giúp cả nhóm dùng cùng tiêu chí trước khi hợp nhất mã. Sau merge, phân tích trên nhánh chính cho biết chất lượng đang ổn định hay suy giảm theo thời gian.

Trong phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, bài học này trình bày cách kết nối các điểm kiểm tra trong IDE, trước commit, trong PR và sau merge bằng rule, quality profile, quality gate và các chỉ số coverage, duplication, complexity. Mục tiêu là phát hiện vấn đề sớm, tập trung vào mã mới và biến kết quả phân tích thành hành động cải tiến có thể theo dõi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn loại kiểm tra phù hợp với từng thời điểm trong vòng đời thay đổi mã.
- Giải thích vai trò của rule, quality profile và quality gate.
- Đọc coverage, duplication và complexity mà không diễn giải chúng như những thước đo tuyệt đối.
- Phân loại cảnh báo, quyết định cách xử lý và ghi lại lý do cho ngoại lệ.
- Thiết kế vòng phản hồi để chất lượng mã mới được cải thiện qua từng commit và PR.

## 2. Một vòng phản hồi liên tục gồm những gì?

Continuous inspection là quá trình phân tích mã lặp lại theo các thay đổi, thay vì chỉ đánh giá chất lượng ở cuối dự án. Mỗi lần kiểm tra cần tạo ra một phản hồi có thể hành động: vị trí vấn đề, quy tắc bị vi phạm, mức độ ảnh hưởng và cách xử lý được đề xuất.

Ba khái niệm cấu hình thường phối hợp với nhau:

| Thành phần | Vai trò | Câu hỏi cần trả lời |
|---|---|---|
| **Rule** | Một quy tắc nhận diện mẫu mã hoặc điều kiện có rủi ro, lỗi hay khó bảo trì. | Điều gì cần được phát hiện? |
| **Quality profile** | Tập hợp các rule được bật và cấu hình cho một ngôn ngữ hoặc phạm vi mã. | Những quy tắc nào đang áp dụng cho dự án? |
| **Quality gate** | Bộ điều kiện quyết định kết quả chất lượng có đạt yêu cầu hay không. | Kết quả nào được phép đi tiếp? |

Ví dụ, một rule có thể phát hiện phương thức có độ phức tạp quá cao. Quality profile quyết định rule đó có được bật cho dự án hay không. Quality gate có thể quy định rằng mã mới không được tạo thêm vấn đề nghiêm trọng và phải đạt mức coverage tối thiểu đã thống nhất. Rule phát hiện vấn đề; profile chọn bộ quy tắc; gate đưa ra quyết định dựa trên kết quả.

Một vòng phản hồi điển hình:

```mermaid
flowchart TD
    A[Viết hoặc sửa mã trong IDE] --> B[Kiểm tra cục bộ trước commit]
    B --> C[Tạo pull request]
    C --> D[CI chạy build, test và phân tích mã]
    D --> E{Quality gate đạt?}
    E -- Chưa đạt --> F[Đọc cảnh báo và sửa mã]
    F --> D
    E -- Đạt --> G[Review và merge]
    G --> H[Phân tích nhánh chính sau merge]
    H --> I[Theo dõi xu hướng và điều chỉnh rule, profile, gate]
    I --> A
```

Các điểm kiểm tra dùng chung một bộ tiêu chí đã được nhóm thống nhất, nhưng khác nhau về tốc độ, phạm vi và mức độ nghiêm ngặt. IDE cần phản hồi nhanh. CI cần kết quả có thể tái lập. Phân tích sau merge cần cho thấy xu hướng của toàn bộ nhánh chính.

## 3. Kiểm tra ngay trong IDE

IDE là nơi thích hợp để phát hiện vấn đề khi lập trình viên đang viết hoặc chỉnh sửa một đoạn mã. Tích hợp phân tích tĩnh vào IDE có thể hiển thị lỗi cú pháp, vi phạm quy tắc, cấu trúc khó đọc hoặc độ phức tạp đáng chú ý ngay cạnh dòng mã liên quan.

### Thiết lập để phản hồi có ích

1. **Chọn đúng dự án và ngôn ngữ.** Đảm bảo plugin hoặc công cụ phân tích nhận diện đúng cấu hình của repository.
2. **Đồng bộ quality profile.** Dùng cùng phiên bản rule và cấu hình mà CI áp dụng, nếu công cụ hỗ trợ đồng bộ. Nếu profile ở máy cá nhân khác CI, kết quả có thể không khớp.
3. **Bật phản hồi nhanh.** Ưu tiên kiểm tra file đang mở, vùng mã vừa sửa hoặc phân tích theo yêu cầu. Tránh buộc mỗi thao tác gõ phím phải chạy một quy trình toàn repository.
4. **Đọc cảnh báo trong ngữ cảnh.** Xem đoạn mã, rule, lý do và tác động trước khi sửa. Một cảnh báo về độ phức tạp có thể gợi ý tách nhánh điều kiện; một cảnh báo duplication có thể cho thấy logic đã được sao chép.
5. **Chạy lại kiểm tra sau khi sửa.** Xác nhận cảnh báo đã hết và thay đổi không tạo ra vấn đề mới.

### Cách xử lý cảnh báo tại IDE

Giả sử một phương thức vừa được bổ sung nhiều nhánh `if` lồng nhau. Công cụ báo độ phức tạp cao. Thay vì chỉ tách phương thức để làm biến mất cảnh báo, hãy xem các nhánh có đại diện cho những trách nhiệm khác nhau hay không. Có thể đặt tên cho các điều kiện, tách phần quyết định khỏi phần thực thi hoặc dùng cấu trúc phù hợp hơn. Sau đó chạy test để bảo đảm hành vi vẫn đúng.

Không phải cảnh báo nào cũng cần sửa ngay trong lúc đang gõ. Có thể ghi nhận một vấn đề cần trao đổi trong PR nếu việc sửa đòi hỏi thay đổi thiết kế lớn. Tuy nhiên, lỗi rõ ràng trong phần mã vừa viết nên được xử lý trước khi chuyển sang bước tiếp theo.

## 4. Kiểm tra trước commit

Trước commit, mục tiêu là kiểm tra nhanh phần thay đổi chuẩn bị đưa vào lịch sử Git. Đây là lớp bảo vệ gần với hành động commit nhất, giúp tránh đưa lỗi đơn giản hoặc định dạng không nhất quán vào PR.

Một chuỗi kiểm tra cục bộ thường gồm:

- Formatter để chuẩn hóa định dạng.
- Linter hoặc phân tích tĩnh để tìm lỗi và vi phạm rule.
- Kiểm tra kiểu dữ liệu hoặc biên dịch nếu dự án có sử dụng.
- Unit test liên quan đến phần mã vừa thay đổi.
- Kiểm tra các tệp được stage để chắc chắn commit chỉ chứa nội dung dự định.

Có thể gắn các lệnh này vào Git hook như `pre-commit` hoặc `pre-push`. Ví dụ minh họa:

```sh
# Các lệnh thực tế phụ thuộc vào package manager và script của dự án.
git diff --cached --check
npm run lint
npm test -- --runInBand
```

Đây chỉ là ví dụ về cách tổ chức bước kiểm tra; không phải mọi repository đều dùng npm hoặc hỗ trợ đúng các tham số trên. Hãy gọi script chuẩn đã được dự án định nghĩa để kết quả giữa máy cá nhân và CI nhất quán.

### Giữ bước pre-commit nhanh và đáng tin cậy

- Chạy trên phần mã liên quan khi có thể, để thời gian phản hồi đủ ngắn cho thói quen sử dụng thường xuyên.
- Dùng cùng phiên bản runtime, dependency và cấu hình quan trọng với CI.
- Hiển thị rõ lệnh thất bại và cách chạy lại.
- Tránh biến hook thành một bản sao chậm của toàn bộ pipeline CI.
- Không xem hook là ranh giới bảo đảm chất lượng duy nhất. Hook có thể không được cài đặt hoặc có thể bị bỏ qua; CI vẫn cần chạy các kiểm tra bắt buộc ở phía máy chủ.

Nếu một hook thất bại, trước hết xác định lỗi thuộc mã nguồn, cấu hình hay môi trường. Không nên bỏ qua hook chỉ để commit nhanh mà không ghi nhận nguyên nhân. Nếu cần ngoại lệ tạm thời, hãy trao đổi với nhóm và tạo việc theo dõi để đóng ngoại lệ.

## 5. Kiểm tra trong pull request

PR là điểm kiểm tra chung của nhóm. Người viết, reviewer và hệ thống CI cùng xem xét một tập thay đổi có phạm vi xác định. Tại đây, kiểm tra cần đủ rộng để đánh giá khả năng build, hành vi và chất lượng của thay đổi trước khi merge.

### CI nên kiểm tra những gì?

Một pipeline PR thường có các nhóm bước sau:

1. **Build hoặc compile:** xác nhận mã có thể được biên dịch hoặc đóng gói.
2. **Automated tests:** chạy unit test và các nhóm test phù hợp với phạm vi dự án.
3. **Static analysis:** áp dụng quality profile để tìm bug, vấn đề bảo mật nếu profile có cấu hình, code smell, duplication và complexity bất thường.
4. **Coverage analysis:** tính mức độ mã được test thực thi, đặc biệt chú ý phần mã mới hoặc phần bị thay đổi.
5. **Quality gate:** đánh giá các điều kiện đã thống nhất và trả trạng thái đạt hoặc không đạt.

Kết quả cần được hiển thị ngay trên PR dưới dạng trạng thái kiểm tra, báo cáo hoặc chú thích gắn với dòng mã. Reviewer có thể dùng kết quả này để tập trung vào quyết định thiết kế, tính đúng đắn và khả năng bảo trì thay vì tự tìm mọi vi phạm máy móc.

### Tập trung vào mã mới

Ở repository lâu năm, có thể tồn tại nhiều vấn đề cũ chưa được xử lý. Nếu mỗi PR đều phải sửa toàn bộ nợ kỹ thuật tích lũy, nhóm sẽ khó duy trì tốc độ giao hàng. Một cách thực tế là đặt quality gate nghiêm với **mã mới**, đồng thời theo dõi và giảm dần vấn đề cũ theo kế hoạch.

Để cách làm này công bằng, nhóm cần xác định rõ khái niệm “mã mới”, chẳng hạn dựa trên nhánh đích, mốc phát hành hoặc khoảng thời gian đã cấu hình trong công cụ. Các thành viên phải hiểu cùng một baseline; nếu baseline thay đổi tùy tiện, kết quả giữa các PR sẽ khó so sánh.

Coverage tổng thể và coverage của mã mới trả lời hai câu hỏi khác nhau. Coverage tổng thể cho biết trạng thái của toàn repository. Coverage mã mới cho biết phần thay đổi gần đây có được test thực thi hay không. Với một dự án có nhiều mã cũ chưa có test, chỉ số mã mới giúp nhóm cải thiện dần mà không phải chờ xử lý toàn bộ lịch sử.

### Quality gate và quyết định merge

Quality gate là điều kiện tự động để xác định kết quả phân tích có đạt chính sách của nhóm hay không. Một gate có thể kết hợp các điều kiện như:

- Không có issue mới thuộc mức nghiêm trọng mà nhóm quy định là chặn merge.
- Coverage trên mã mới đạt ngưỡng mục tiêu.
- Duplication trên mã mới không vượt ngưỡng đã thống nhất.
- Không có điều kiện chất lượng bắt buộc nào bị vi phạm.

Ngưỡng cụ thể phải dựa trên ngôn ngữ, loại hệ thống, rủi ro và năng lực kiểm thử của dự án. Ví dụ, nhóm có thể thử đặt coverage mã mới ở mức 80% và duplication ở mức không quá 3% để minh họa một chính sách. Đây không phải ngưỡng mặc định phù hợp cho mọi dự án. Hãy xem xét khả năng đo chính xác, loại mã được sinh tự động, đặc thù framework và chi phí bảo trì trước khi chốt ngưỡng.

Khi gate không đạt, người viết cần mở báo cáo, xác định điều kiện thất bại và sửa nguyên nhân. Nếu kết quả phân tích có vẻ sai, hãy kiểm tra rule, phạm vi file, baseline và cấu hình trước khi tạo ngoại lệ. Chỉ merge khi các kiểm tra bắt buộc đã đạt hoặc ngoại lệ đã được người có thẩm quyền chấp thuận theo quy trình của nhóm và có lý do được ghi lại.

## 6. Kiểm tra sau merge

Merge không kết thúc vòng kiểm tra. Sau khi thay đổi vào nhánh chính, CI nên chạy lại các bước cần thiết trên trạng thái tích hợp thực tế. Điều này xác nhận rằng thay đổi vẫn hợp lệ khi kết hợp với những commit khác và cung cấp baseline mới cho các lần phân tích tiếp theo.

Hoạt động sau merge có thể gồm:

- Chạy build, test và phân tích trên nhánh chính.
- Cập nhật báo cáo chất lượng và baseline mã mới theo cấu hình của công cụ.
- Theo dõi xu hướng coverage, duplication, complexity và số lượng issue theo thời gian.
- Kiểm tra các cảnh báo mới xuất hiện sau khi tích hợp, kể cả cảnh báo không gắn trực tiếp với một dòng trong PR.
- Tạo công việc có người phụ trách và thời hạn cho vấn đề cần xử lý sau.

Ví dụ, một PR có thể đạt gate vì coverage của mã mới đủ cao, nhưng sau nhiều lần merge, coverage tổng thể vẫn giảm do các khu vực khác liên tục được bổ sung mà không có test. Dashboard theo xu hướng giúp nhóm nhận ra vấn đề ở cấp hệ thống và lên kế hoạch cải thiện. Tương tự, complexity tăng dần ở một thành phần có thể báo hiệu trách nhiệm đang tập trung quá nhiều vào một nơi.

Nên phân biệt kết quả phân tích mã sau merge với giám sát vận hành. Continuous inspection cho biết đặc điểm và rủi ro trong mã nguồn; log, metric và cảnh báo runtime cho biết hành vi của hệ thống khi chạy. Hai nguồn thông tin bổ sung cho nhau, nhưng không thay thế nhau.

## 7. Đọc các chỉ số chất lượng

Các chỉ số hữu ích khi được diễn giải cùng ngữ cảnh, xu hướng và mục tiêu của nhóm. Không nên tối ưu một con số bằng cách làm giảm giá trị thiết kế hoặc độ tin cậy của hệ thống.

| Chỉ số | Ý nghĩa | Cách đọc và giới hạn |
|---|---|---|
| **Coverage** | Tỷ lệ dòng lệnh, nhánh hoặc phần mã được thực thi trong các lần chạy test, tùy cách công cụ đo. | Coverage cao không chứng minh test kiểm tra đúng kết quả. Xem cả assertion, trường hợp biên và chất lượng test; ưu tiên theo dõi coverage của mã mới. |
| **Duplication** | Tỷ lệ hoặc khối lượng mã bị công cụ nhận diện là trùng lặp theo thuật toán và ngưỡng cấu hình. | Một đoạn lặp ngắn chưa chắc cần trừu tượng hóa. Xem logic có thay đổi cùng nhau không, abstraction có dễ hiểu không và duplication có làm tăng chi phí sửa lỗi không. |
| **Complexity** | Mức độ phức tạp của luồng điều khiển hoặc cấu trúc nhận thức, thường được đo bằng một hay nhiều chỉ số. | Complexity cao có thể làm tăng số đường đi cần kiểm thử và khó hiểu. Xem xét tách trách nhiệm, đơn giản hóa điều kiện và bổ sung test phù hợp. |
| **Issues** | Các phát hiện từ rule, có thể được phân loại thành bug, vulnerability, code smell hoặc nhóm tương ứng của công cụ. | Số lượng đơn thuần chưa đủ; cần xem loại vấn đề, mức độ, vị trí, khả năng khai thác hoặc ảnh hưởng và độ tin cậy của phát hiện. |

### Coverage không đồng nghĩa với chất lượng test

Một test có thể chạy qua một dòng mã mà không kiểm tra kết quả của dòng đó. Vì vậy, coverage 100% vẫn có thể bỏ sót lỗi logic. Khi xem báo cáo, hãy hỏi:

- Các nhánh quan trọng và trường hợp biên đã được kiểm tra chưa?
- Test có assertion đủ cụ thể để phát hiện hành vi sai không?
- Có test cho lỗi đầu vào, trạng thái không hợp lệ hoặc phụ thuộc bị lỗi không?
- Những dòng không được cover có thực sự nằm trên đường xử lý quan trọng không?

### Duplication cần được đánh giá theo ý nghĩa

Hai đoạn mã giống nhau về cú pháp có thể phục vụ hai quy tắc nghiệp vụ khác nhau. Gộp chúng thành một hàm dùng chung đôi khi tạo ra abstraction khó hiểu hoặc khiến thay đổi ở một nơi ảnh hưởng ngoài dự kiến. Ngược lại, sao chép cùng một thuật toán xử lý dữ liệu ở nhiều nơi có thể khiến bản sửa lỗi bị bỏ sót. Hãy đánh giá khả năng thay đổi cùng nhau và trách nhiệm nghiệp vụ trước khi refactor.

### Complexity là tín hiệu để xem lại thiết kế

Complexity cao thường xuất hiện khi một phương thức chứa nhiều nhánh điều kiện, vòng lặp hoặc nhiều trách nhiệm. Hãy xem xét chia nhỏ theo mục đích, đặt tên cho điều kiện phức tạp, giảm trạng thái dùng chung hoặc thay thế chuỗi điều kiện bằng cấu trúc phù hợp. Không nên chia nhỏ một phương thức thành nhiều hàm một dòng chỉ để giảm điểm số nếu luồng xử lý trở nên khó theo dõi hơn.

## 8. Phân loại và xử lý cảnh báo

Kết quả phân tích chỉ tạo ra cải tiến khi có người đánh giá và quyết định bước tiếp theo. Khi nhận một cảnh báo, hãy xử lý theo trình tự:

1. **Xác minh phát hiện.** Đọc rule, vị trí, đoạn mã liên quan và điều kiện kích hoạt.
2. **Đánh giá tác động.** Xác định ảnh hưởng tới tính đúng đắn, bảo mật, khả năng bảo trì hoặc chi phí thay đổi.
3. **Chọn cách xử lý.** Sửa mã, bổ sung test, điều chỉnh thiết kế, chuyển thành công việc theo dõi hoặc đề xuất ngoại lệ có căn cứ.
4. **Ghi nhận quyết định.** Với vấn đề chưa sửa hoặc ngoại lệ, lưu lý do, người chịu trách nhiệm và thời điểm xem xét lại.
5. **Kiểm tra lại.** Chạy phân tích và test sau khi sửa để xác nhận kết quả.

Một số nhóm phát hiện thường gặp:

| Nhóm | Ý nghĩa thường gặp | Hướng xử lý |
|---|---|---|
| **Bug** | Mẫu mã có khả năng dẫn đến hành vi sai hoặc lỗi thực thi. | Tái hiện, xác định điều kiện gây lỗi, sửa và bổ sung test hồi quy. |
| **Vulnerability** | Mẫu mã có thể tạo ra điểm yếu bảo mật. | Đánh giá đường khai thác và dữ liệu liên quan; ưu tiên xử lý theo mức rủi ro và chính sách bảo mật. |
| **Code smell** | Cấu trúc làm mã khó hiểu, khó sửa hoặc dễ phát sinh lỗi về sau. | Cân nhắc refactor dựa trên tác động và phạm vi thay đổi. |
| **False positive** | Công cụ báo vấn đề nhưng ngữ cảnh cho thấy phát hiện không áp dụng. | Xác minh bằng bằng chứng; điều chỉnh phạm vi hoặc rule khi phù hợp và ghi lại lý do. |
| **Accepted risk / Won't fix** | Nhóm quyết định chấp nhận rủi ro hoặc không sửa phát hiện. | Nêu lý do, phạm vi, người phê duyệt và điều kiện xem xét lại; không dùng như cách xóa cảnh báo hàng loạt. |

Tên trạng thái và cách phân loại có thể khác nhau giữa các công cụ. Không nên đồng nhất severity do công cụ gán với priority của nhóm: severity mô tả mức độ vấn đề theo quy tắc phân tích, còn priority còn phụ thuộc bối cảnh sản phẩm, khả năng xảy ra, mức ảnh hưởng và thời hạn xử lý.

## 9. Ví dụ xuyên suốt: bổ sung chức năng tính phí

Giả sử một PR bổ sung chức năng tính phí theo loại khách hàng và thời hạn sử dụng.

**Trong IDE:** công cụ phát hiện phương thức tính phí có nhiều nhánh điều kiện lồng nhau. Người viết tách phần xác định mức phí thành các hàm nhỏ có tên theo quy tắc nghiệp vụ, rồi chạy test cho từng loại khách hàng.

**Trước commit:** formatter, linter và unit test chạy thành công. Người viết kiểm tra diff đã stage để bảo đảm chỉ có mã nguồn và test dự định được đưa vào commit.

**Trong PR:** CI chạy build, test và phân tích tĩnh. Báo cáo cho thấy một nhánh điều kiện mới chưa được test và một đoạn kiểm tra thời hạn bị lặp với module hiện có. Người viết bổ sung test cho trường hợp hết hạn, sau đó dùng hàm dùng chung đã có vì hai nơi thực sự áp dụng cùng quy tắc nghiệp vụ. Coverage mã mới tăng và duplication giảm. Quality gate chuyển sang đạt.

**Sau merge:** pipeline chạy lại trên nhánh chính. Dashboard ghi nhận coverage mã mới và xu hướng complexity. Nếu các PR tiếp theo tiếp tục làm tăng độ phức tạp ở module tính phí, nhóm có thể ưu tiên một công việc thiết kế trước khi module trở nên khó thay đổi.

Ví dụ cho thấy mỗi lớp kiểm tra có một vai trò: IDE hỗ trợ sửa ngay, pre-commit lọc lỗi nhanh, PR đưa ra quyết định chung dựa trên CI và review, còn sau merge cung cấp dữ liệu để cải tiến dài hạn.

## 10. Nguyên tắc vận hành vòng phản hồi

- **Đưa phản hồi đến gần thời điểm tạo ra vấn đề.** Cảnh báo càng sớm càng ít tốn công tìm lại ngữ cảnh.
- **Giữ cấu hình nhất quán.** IDE và CI nên dùng cùng rule, quality profile và cách xác định mã mới.
- **Đặt gate có thể hành động.** Mỗi điều kiện phải đo được, có ý nghĩa và có người chịu trách nhiệm khi không đạt.
- **Ưu tiên chất lượng mã mới.** Ngăn nợ kỹ thuật tăng thêm trong khi xử lý mã cũ theo kế hoạch thực tế.
- **Đánh giá chỉ số theo xu hướng.** Một lần tăng hoặc giảm có thể do thay đổi phạm vi đo; hãy xem cả nguyên nhân và diễn biến qua nhiều lần phân tích.
- **Quản lý ngoại lệ minh bạch.** Ngoại lệ cần có lý do, người chấp thuận và thời điểm xem xét lại.
- **Điều chỉnh rule dựa trên bằng chứng.** Nếu một rule liên tục tạo cảnh báo không hữu ích, hãy xem lại cấu hình và ngữ cảnh thay vì tắt rộng rãi ngay lập tức.
- **Kết hợp tự động hóa với review của con người.** Công cụ hỗ trợ phát hiện mẫu vấn đề; reviewer vẫn cần đánh giá nghiệp vụ, kiến trúc và khả năng hiểu mã.

## 11. Checklist áp dụng cho một thay đổi

### Trong IDE

- [ ] IDE nhận diện đúng dự án và quality profile.
- [ ] Các cảnh báo mới trong phần mã đang sửa đã được xem xét.
- [ ] Những cảnh báo được giữ lại có lý do rõ ràng.

### Trước commit

- [ ] Formatter, lint và các kiểm tra cục bộ cần thiết đã chạy.
- [ ] Test liên quan đã chạy và kết quả được kiểm tra.
- [ ] Diff đã stage chỉ chứa nội dung dự định commit.

### Trong pull request

- [ ] CI build và test thành công.
- [ ] Báo cáo phân tích đã được đọc, đặc biệt là vấn đề trên mã mới.
- [ ] Coverage, duplication và complexity được xem xét trong ngữ cảnh.
- [ ] Quality gate đạt hoặc ngoại lệ được phê duyệt và ghi nhận theo quy trình.
- [ ] Reviewer hiểu các rủi ro còn lại và cách theo dõi chúng.

### Sau merge

- [ ] Pipeline trên nhánh chính đã hoàn tất.
- [ ] Kết quả phân tích và baseline đã được cập nhật.
- [ ] Vấn đề cần xử lý tiếp có người phụ trách và thời hạn.
- [ ] Xu hướng chất lượng được xem lại định kỳ để điều chỉnh rule, profile hoặc gate khi có bằng chứng.

Khi các bước này được thực hiện đều đặn, chất lượng mã trở thành một phần của quy trình phát triển hằng ngày. Nhóm nhận diện vấn đề sớm hơn, quyết định merge dựa trên tiêu chí rõ ràng và dùng dữ liệu sau merge để cải tiến liên tục.
