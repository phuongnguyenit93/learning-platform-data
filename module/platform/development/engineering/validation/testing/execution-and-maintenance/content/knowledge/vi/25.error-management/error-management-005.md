# Quản lý vòng đời từ phát hiện đến sửa, xác nhận và đóng

Một lỗi được phát hiện trong kiểm thử chỉ tạo ra giá trị khi nhóm có thể ghi nhận, tái hiện, phân loại, giao đúng người xử lý, xác minh bản sửa và xác nhận lỗi đã được giải quyết. Nếu thiếu một bước, defect có thể bị thất lạc, bị sửa sai nguyên nhân, quay lại ở lần phát hành sau hoặc bị đóng khi chưa có bằng chứng.

Quản lý vòng đời defect là quy trình phối hợp giữa kiểm thử, phát triển, vận hành và người phụ trách sản phẩm. Quy trình cần duy trì một nguồn thông tin thống nhất từ lúc phát hiện đến khi đóng, liên kết ticket với test run, build, môi trường, log, trace và bằng chứng xác nhận. Mục tiêu là giải quyết lỗi theo mức độ ảnh hưởng, giữ lịch sử quyết định và bảo đảm bản sửa không làm hỏng chức năng liên quan.

## 1. Phân biệt defect, failure và incident

Các thuật ngữ này liên quan nhưng mô tả những khía cạnh khác nhau:

- **Defect (lỗi trong sản phẩm):** sai sót trong yêu cầu, thiết kế, mã nguồn, cấu hình hoặc dữ liệu khiến sản phẩm có khả năng hoạt động không đúng.
- **Failure (biểu hiện thất bại):** hành vi sai quan sát được khi thực thi, chẳng hạn assertion không đạt, API trả kết quả ngoài mong đợi hoặc trang không tải được.
- **Incident (sự cố):** sự kiện ảnh hưởng đến người dùng hoặc dịch vụ trong môi trường vận hành, cần phối hợp ứng phó và khôi phục.

Một defect có thể được phát hiện trước khi gây incident. Một incident có thể bắt nguồn từ một hoặc nhiều defect, cấu hình sai, dữ liệu bất thường hoặc sự cố hạ tầng. Một test failure cũng chưa chắc là defect sản phẩm: test có thể sai, dữ liệu không được chuẩn bị, môi trường không sẵn sàng hoặc runner gặp lỗi. Khi tiếp nhận báo cáo, hãy xác minh bản chất trước khi gán nguyên nhân.

## 2. Vòng đời defect tổng quát

Tên trạng thái cụ thể tùy công cụ quản lý công việc, nhưng luồng xử lý nên thể hiện rõ các bước và điều kiện chuyển trạng thái.

```mermaid
flowchart TD
    A[Phát hiện failure] --> B[Ghi nhận defect]
    B --> C[Triage và phân loại]
    C --> D{Đủ thông tin và có thể tái hiện?}
    D -->|Chưa đủ| E[Yêu cầu bổ sung / điều tra]
    E --> D
    D -->|Đã xác nhận| F[Phân công và phân tích nguyên nhân]
    F --> G[Đề xuất và triển khai bản sửa]
    G --> H[Review và build kiểm thử]
    H --> I[Retest trên điều kiện gây lỗi]
    I --> J{Lỗi đã được sửa?}
    J -->|Chưa| K[Reopen / trả lại xử lý]
    K --> F
    J -->|Rồi| L[Regression và đánh giá tác động]
    L --> M{Không phát sinh lỗi liên quan?}
    M -->|Không| K
    M -->|Có| N[QA xác nhận và đóng]
```

Một defect thường đi qua các trạng thái như `New`, `Triaged`, `Assigned`, `In Progress`, `Resolved`, `Ready for Retest`, `Verified` và `Closed`. Có thể có thêm `Rejected`, `Duplicate`, `Deferred`, `Cannot Reproduce` hoặc `Reopened`. Không cần ép mọi công cụ dùng đúng các tên này; điều quan trọng là định nghĩa ý nghĩa, người chịu trách nhiệm và điều kiện chuyển trạng thái.

| Giai đoạn | Mục tiêu | Kết quả cần có |
|---|---|---|
| Phát hiện và ghi nhận | Lưu failure cùng điều kiện và bằng chứng | Ticket đủ thông tin, có liên kết đến lần chạy |
| Triage | Xác định tính hợp lệ, ảnh hưởng và mức ưu tiên | Severity, priority, phạm vi và quyết định xử lý |
| Phân công và điều tra | Tìm thành phần gây lỗi và nguyên nhân gốc | Owner, giả thuyết, bằng chứng kỹ thuật |
| Sửa lỗi | Thay đổi sản phẩm hoặc cấu hình để loại bỏ nguyên nhân | Commit/PR, review, build và ghi chú thay đổi |
| Retest | Xác minh lỗi gốc đã được sửa | Kết quả tái kiểm thử trên build có bản sửa |
| Regression | Kiểm tra chức năng liên quan và luồng trọng yếu | Kết quả hồi quy và bằng chứng không phát sinh lỗi mới |
| Đóng | QA hoặc người có thẩm quyền xác nhận hoàn tất | Trạng thái Closed, ngày đóng và liên kết bằng chứng |

## 3. Ghi nhận defect ngay khi phát hiện

Ticket cần đủ chi tiết để người khác hiểu lỗi mà không phải hỏi lại những thông tin cơ bản. Ghi nhận càng gần thời điểm phát hiện càng tốt, khi dữ liệu và bằng chứng vẫn còn.

Một báo cáo nên có:

- **Tiêu đề ngắn và cụ thể:** mô tả hành vi sai cùng khu vực bị ảnh hưởng.
- **Môi trường:** URL, môi trường, build/commit, browser, phiên bản, hệ điều hành và thiết bị nếu có.
- **Điều kiện tiên quyết:** tài khoản thử nghiệm, vai trò, dữ liệu ban đầu, feature flag, locale và trạng thái phiên.
- **Các bước tái hiện:** bước đánh số, đủ cụ thể để người khác thực hiện độc lập.
- **Kết quả mong đợi:** hành vi theo yêu cầu hoặc tiêu chí chấp nhận.
- **Kết quả thực tế:** điều quan sát được, thông báo lỗi và thời điểm xảy ra.
- **Tần suất:** luôn xảy ra, thỉnh thoảng, chỉ một lần hoặc chỉ trong một cấu hình.
- **Bằng chứng:** screenshot, video, log, trace, request/correlation ID, report và stack trace.
- **Phạm vi ảnh hưởng:** vai trò người dùng, chức năng, nền tảng và luồng nghiệp vụ liên quan.

Ví dụ tiêu đề tốt: “Không lưu được địa chỉ giao hàng khi locale là `vi-VN` trên Safari iOS”. Tiêu đề “Lỗi checkout” quá rộng và không giúp triage hoặc tìm kiếm hiệu quả.

Các bước tái hiện nên tránh giả định ngầm. Thay vì ghi “đăng nhập rồi lưu hồ sơ”, hãy nêu vai trò tài khoản, trang cần mở, trường cần nhập, hành động và trạng thái quan sát. Nếu lỗi phụ thuộc dữ liệu đặc biệt, mô tả cách tạo dữ liệu đó hoặc đính kèm fixture đã làm sạch.

### Mẫu defect có thể dùng trong ticket

```text
Tiêu đề:
Môi trường / URL:
Build / commit:
Browser / phiên bản / OS / thiết bị:
Ngày giờ phát hiện (UTC hoặc kèm múi giờ):
Run ID / test ID / test execution ID:

Điều kiện tiên quyết:
1.
2.

Các bước tái hiện:
1.
2.
3.

Kết quả mong đợi:
Kết quả thực tế:
Tần suất:
Phạm vi người dùng / chức năng bị ảnh hưởng:
Severity đề xuất:
Priority đề xuất:

Bằng chứng:
- Screenshot / video:
- Log / trace / request ID:
- Artifact / report:

Ghi chú dữ liệu đã làm sạch:
```

Không đưa mật khẩu, token, cookie xác thực, private key hoặc dữ liệu cá nhân không cần thiết vào ticket. Dùng tài khoản thử nghiệm và fixture giả lập; làm sạch HAR, log, screenshot và payload trước khi chia sẻ.

## 4. Xác minh báo cáo trước khi tạo defect chính thức

Không phải mọi test failure đều cần mở defect sản phẩm. Người tiếp nhận cần xác định liệu kết quả có đến từ sản phẩm, test, dữ liệu, môi trường hay công cụ thực thi.

Một trình tự kiểm tra hữu ích:

1. Xác nhận đúng build, môi trường và cấu hình được báo cáo.
2. Kiểm tra test có đúng mục tiêu và assertion có phản ánh yêu cầu không.
3. Chạy lại theo đúng điều kiện nếu thao tác an toàn; giữ lại lần thất bại đầu tiên.
4. Kiểm tra log, trace, request, dữ liệu và trạng thái dịch vụ phụ thuộc.
5. Thử một test hoặc thao tác độc lập để phân biệt lỗi sản phẩm với lỗi harness.
6. Xác định phạm vi: một browser, một vai trò, một tenant, một khu vực dữ liệu hay mọi môi trường.
7. Ghi rõ điều gì đã được xác nhận và điều gì vẫn là giả thuyết.

Nếu test sai hoặc selector đã lỗi thời, tạo công việc sửa test. Nếu môi trường không sẵn sàng, xử lý sự cố môi trường hoặc đánh dấu lần chạy bị chặn theo quy ước. Nếu failure tái hiện ổn định và hành vi thực tế trái yêu cầu, mở defect sản phẩm. Có thể liên kết một ticket điều tra với defect sau khi nguyên nhân được xác nhận.

## 5. Triage: đánh giá ảnh hưởng và quyết định ưu tiên

Triage là bước đánh giá defect để quyết định mức độ nghiêm trọng, thời điểm xử lý và người chịu trách nhiệm. Nên thực hiện định kỳ và có đại diện phù hợp từ QA, phát triển, sản phẩm và vận hành khi cần.

### Severity và priority là hai khái niệm khác nhau

- **Severity (mức độ nghiêm trọng):** mức tác động của lỗi đến chức năng, dữ liệu, bảo mật, người dùng hoặc hoạt động kinh doanh.
- **Priority (độ ưu tiên):** thứ tự và thời điểm nhóm dự kiến xử lý lỗi so với các công việc khác.

Một lỗi nghiêm trọng có thể có priority thấp hơn trong trường hợp rất hiếm, có biện pháp giảm thiểu và không nằm trong phạm vi phát hành hiện tại. Một lỗi có severity trung bình vẫn có thể được ưu tiên cao nếu ảnh hưởng đến chiến dịch hoặc thời hạn phát hành sắp tới. Hai giá trị nên được ghi riêng và có người chịu trách nhiệm quyết định.

| Mức severity tham khảo | Tác động điển hình | Ví dụ |
|---|---|---|
| Critical / Blocker | Ngừng luồng nghiệp vụ trọng yếu, mất hoặc sai lệch dữ liệu nghiêm trọng, rủi ro bảo mật lớn, không có cách giảm thiểu an toàn | Không thể hoàn tất giao dịch cốt lõi trên mọi nền tảng được hỗ trợ |
| High / Major | Chức năng quan trọng bị lỗi, nhiều người dùng hoặc một nhóm người dùng lớn bị ảnh hưởng, workaround hạn chế | Người dùng không thể cập nhật hồ sơ hoặc thanh toán trên một nền tảng được hỗ trợ |
| Medium | Chức năng phụ hoặc một phần luồng bị ảnh hưởng, có workaround hợp lý | Bộ lọc nâng cao không hoạt động trong một cấu hình |
| Low / Minor | Lỗi hiển thị hoặc bất tiện nhỏ, không làm sai dữ liệu hay chặn luồng chính | Khoảng cách hoặc căn lề không nhất quán |

Đây là thang tham khảo; tổ chức cần định nghĩa tiêu chí cụ thể, ví dụ số lượng người dùng, khả năng mất dữ liệu, rủi ro pháp lý, mức ảnh hưởng doanh thu và điều kiện phát hành. Không tự gán Critical chỉ vì lỗi khó tái hiện.

### Chọn priority

Khi chọn priority, cân nhắc severity, tần suất, phạm vi người dùng, thời điểm phát hành, mức rủi ro khi trì hoãn, chi phí workaround và phụ thuộc kỹ thuật. Ghi lý do cho quyết định ưu tiên cao hoặc hoãn xử lý để người khác hiểu bối cảnh.

## 6. Phân công và quản lý trách nhiệm

Mỗi defect cần một owner chịu trách nhiệm điều phối bước tiếp theo. Owner có thể là kỹ sư phát triển, QA, đội nền tảng hoặc người phụ trách tích hợp tùy nguyên nhân. Người báo cáo và người sửa không nhất thiết là cùng một người.

Khi phân công, xác định:

- Nhóm hoặc component sở hữu khu vực lỗi.
- Người chịu trách nhiệm cập nhật ticket và thời hạn phản hồi.
- Người hỗ trợ phân tích nếu lỗi liên quan nhiều service.
- Người xác nhận bản sửa, thường là QA hoặc người đại diện nghiệp vụ.
- Các ticket phụ thuộc, PR, incident hoặc thay đổi cấu hình liên quan.

Không để ticket ở trạng thái `Assigned` mà không có người cụ thể hoặc không có bước tiếp theo. Nếu chưa xác định component, giao cho đầu mối triage có thời hạn điều tra thay vì để ticket vô chủ.

## 7. Điều tra nguyên nhân gốc

Sửa biểu hiện mà không tìm nguyên nhân gốc có thể khiến lỗi quay lại. Phân tích cần dựa trên bằng chứng từ test, log, trace, thay đổi mã nguồn và cấu hình.

Một quy trình điều tra:

1. Tái hiện trên build và dữ liệu đã ghi nhận.
2. Thu hẹp phạm vi đến test, component, request hoặc điều kiện nhỏ nhất.
3. So sánh hành vi đúng và sai, bao gồm phiên bản hoặc môi trường có khác biệt.
4. Xác định thời điểm lỗi xuất hiện và thay đổi gần nhất có liên quan.
5. Kiểm tra các giả thuyết về logic, dữ liệu, đồng thời, timeout, cấu hình, dependency và môi trường.
6. Xác định nguyên nhân trực tiếp và yếu tố góp phần.
7. Ghi nguyên nhân vào ticket cùng bằng chứng hỗ trợ.

Có thể dùng kỹ thuật “5 Whys” để lần từ biểu hiện đến nguyên nhân hệ thống. Ví dụ, biểu mẫu không lưu vì request timeout; request timeout vì transaction chờ khóa; khóa bị giữ lâu vì một nhánh lỗi không rollback; nhánh đó không được kiểm tra trong test tích hợp. Kết luận cần gắn với log và mã nguồn đã xác minh, không chỉ là chuỗi câu hỏi suy đoán.

Phân biệt nguyên nhân trực tiếp với yếu tố góp phần. Ví dụ, lỗi xử lý transaction là nguyên nhân trực tiếp; thiếu metric về thời gian giữ khóa hoặc thiếu test concurrency là yếu tố khiến lỗi khó phát hiện sớm. Nếu phù hợp, tạo thêm hành động cải tiến cho hệ thống kiểm thử hoặc giám sát.

## 8. Triển khai bản sửa có thể truy vết

Trước khi sửa, kỹ sư cần hiểu tiêu chí chấp nhận và điều kiện tái hiện. Bản sửa nên tập trung vào nguyên nhân đã xác nhận và đi kèm kiểm thử hồi quy phù hợp.

Một thay đổi tốt thường có:

- Liên kết đến defect ID trong nhánh, commit hoặc pull request.
- Mô tả nguyên nhân và cách sửa.
- Test mới hoặc cập nhật test hiện có để tái hiện lỗi trước bản sửa.
- Kiểm tra ảnh hưởng đến API, dữ liệu, cấu hình và component liên quan.
- Review mã nguồn và các kiểm tra CI bắt buộc.
- Ghi chú migration hoặc rollout nếu thay đổi ảnh hưởng dữ liệu hay môi trường.

Không đánh dấu defect `Resolved` chỉ vì đã tạo PR hoặc merge mã. `Resolved` nên có nghĩa là bản sửa đã được triển khai vào build hoặc môi trường xác định và sẵn sàng cho bước xác minh theo quy trình. Ticket cần lưu commit, build number, môi trường triển khai và thời điểm có bản sửa.

Nếu không sửa mã nguồn mà xử lý bằng cấu hình, dữ liệu hoặc rollback, ghi rõ thay đổi vận hành, phạm vi áp dụng và cách khôi phục. Cấu hình tạm thời có thể giải quyết triệu chứng nhưng cần ticket theo dõi để tránh trở thành workaround vô thời hạn.

## 9. Retest: xác nhận lỗi gốc đã được sửa

Retest là chạy lại kịch bản gây lỗi trên build đã chứa bản sửa. Đây là bước trực tiếp xác nhận defect đã được giải quyết.

Khi retest:

1. Xác nhận build hoặc commit có bản sửa.
2. Dùng cùng môi trường, browser, vai trò, dữ liệu và điều kiện đã ghi trong ticket nếu còn phù hợp.
3. Thực hiện đúng các bước tái hiện ban đầu.
4. So sánh kết quả thực tế với tiêu chí chấp nhận.
5. Lưu report, log, trace hoặc screenshot của lần xác minh.
6. Ghi người thực hiện, thời điểm, build và kết quả vào ticket.

Nếu lỗi không còn xuất hiện, ghi `Verified` hoặc trạng thái tương đương, sau đó chuyển sang bước regression và xác nhận đóng theo quy trình. Nếu lỗi vẫn tái hiện, chuyển `Reopened` hoặc trả lại `In Progress`, kèm bằng chứng mới và điều kiện tái hiện. Không sửa bước tái hiện cũ để phù hợp với bản sửa nếu điều kiện ban đầu vẫn hợp lệ.

Nếu không thể retest trên cùng môi trường vì môi trường đã thay đổi hoặc dữ liệu không còn, ghi rõ giới hạn và chọn môi trường thay thế có tương đương được giải thích. Không đánh dấu verified khi chỉ dựa vào việc test không còn chạy hoặc defect không tái hiện do điều kiện kiểm thử đã mất.

## 10. Regression: kiểm tra tác động ngoài lỗi gốc

Retest trả lời câu hỏi “lỗi này đã được sửa chưa?”. Regression trả lời “bản sửa có làm hỏng chức năng khác không?”. Hai hoạt động liên quan nhưng không thay thế nhau.

Phạm vi regression nên dựa trên:

- Component và module có thay đổi.
- Luồng nghiệp vụ gọi đến hoặc phụ thuộc component đó.
- API, schema, event, queue hoặc contract bị ảnh hưởng.
- Browser, thiết bị, vai trò và cấu hình từng có lỗi tương tự.
- Test từng phát hiện defect cùng loại.
- Tích hợp và dịch vụ phụ thuộc có thể bị tác động.

Có thể chạy từ hẹp đến rộng: test đơn vị cho logic sửa, test tích hợp cho ranh giới service, test UI cho luồng người dùng, sau đó chạy smoke hoặc regression suite theo rủi ro. Nếu thay đổi có phạm vi rộng hoặc chạm chức năng trọng yếu, cần mở rộng regression trước khi phát hành.

Ghi lại danh sách test đã chạy và test không chạy cùng lý do. Nếu một test liên quan bị skipped hoặc blocked, người xác nhận cần quyết định liệu phạm vi kiểm tra còn đủ để đóng defect hay cần điều kiện bổ sung.

## 11. Đóng defect và điều kiện cần có

Chỉ đóng khi có bằng chứng rằng bản sửa đã được xác minh và phạm vi kiểm tra cần thiết đã hoàn tất. Một checklist đóng defect:

- Lỗi gốc đã được tái hiện trước bản sửa hoặc có bằng chứng đủ rõ về nguyên nhân.
- Bản sửa đã được tích hợp vào build xác định.
- Retest đạt trên điều kiện gây lỗi hoặc môi trường tương đương có giải thích.
- Regression liên quan đạt hoặc có quyết định chấp nhận rủi ro được ghi nhận.
- Không còn lỗi phụ nghiêm trọng do bản sửa gây ra.
- Ticket liên kết commit/PR, build, test run và artifact xác minh.
- Các bước migration, rollout hoặc cấu hình cần thiết đã hoàn tất.
- QA hoặc người có thẩm quyền đã xác nhận trạng thái cuối.

Khi đóng, ghi ngày, người xác nhận, build đã kiểm tra và kết luận. Nếu defect được giải quyết bằng workaround, ghi rõ đó là quyết định chấp nhận tạm thời hay đã loại bỏ nguyên nhân gốc; không dùng `Closed` để che một việc vẫn còn phải theo dõi.

## 12. Reopen, duplicate, rejected và deferred

Không phải mọi ticket đều kết thúc bằng `Closed` ngay sau triage hoặc một lần retest.

- **Reopened:** lỗi vẫn tồn tại, tái xuất hiện hoặc bản sửa không đáp ứng tiêu chí chấp nhận. Ghi lại bằng chứng mới và liên kết với lần sửa trước.
- **Duplicate:** cùng một nguyên nhân hoặc cùng một defect đã được theo dõi ở ticket khác. Chọn ticket gốc làm nơi theo dõi, liên kết ticket trùng và giữ thông tin phát hiện riêng nếu cần.
- **Rejected / Not a defect:** hành vi thực tế phù hợp yêu cầu hoặc báo cáo dựa trên hiểu nhầm. Phải ghi lý do và bằng chứng, không chỉ đóng ticket mà không giải thích.
- **Deferred:** defect được xác nhận nhưng được hoãn theo quyết định ưu tiên. Ghi lý do, rủi ro, người chấp thuận, thời điểm xem xét lại và workaround nếu có.
- **Cannot reproduce:** chưa thể tái hiện với thông tin hiện có. Ghi môi trường và số lần thử; yêu cầu dữ liệu bổ sung hoặc giữ trạng thái điều tra theo chính sách. Không kết luận rằng lỗi không tồn tại chỉ vì chưa tái hiện được.

Nếu lỗi đã được xác nhận trên production, việc đóng incident hoặc khôi phục dịch vụ có thể diễn ra theo quy trình incident riêng. Defect gốc vẫn có thể cần mở để theo dõi sửa triệt để, kiểm thử hồi quy và hành động phòng ngừa.

## 13. Quản lý thời hạn và giao tiếp

Defect cần có nhịp cập nhật để không bị mắc kẹt. Với lỗi Critical hoặc High, thông báo và escalation phải theo quy trình vận hành của tổ chức. Với lỗi thông thường, owner cần cập nhật trạng thái khi có phát hiện mới, thay đổi ETA hoặc blocker.

Nên ghi:

- Thời điểm tiếp nhận và thời điểm triage.
- Owner hiện tại và nhóm phụ trách.
- ETA hoặc mốc cập nhật tiếp theo nếu đã cam kết.
- Blocker và người có thể gỡ blocker.
- Quyết định hoãn, chấp nhận rủi ro hoặc workaround.
- Thời điểm retest, regression và đóng.

Không nên thay priority chỉ để ticket nằm trong SLA thuận lợi hơn. Nếu mức độ ảnh hưởng thay đổi, cập nhật severity/priority cùng lý do và người ra quyết định. Với defect liên quan nhiều nhóm, chỉ định một owner điều phối để tránh tình trạng mỗi nhóm chờ nhóm khác hành động.

## 14. Chỉ số theo dõi chất lượng vòng đời defect

Các chỉ số giúp phát hiện điểm nghẽn của quy trình. Không nên dùng số lượng ticket đơn lẻ để đánh giá hiệu suất cá nhân vì độ phức tạp và mức ảnh hưởng của lỗi khác nhau.

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Defect arrival rate | Số defect mới theo thời gian hoặc theo build | Nhận diện thay đổi bất thường và khu vực phát sinh lỗi |
| Time to triage | Thời gian từ phát hiện đến khi phân loại | Đánh giá khả năng tiếp nhận và quyết định ưu tiên |
| Time to resolve | Thời gian từ tạo đến khi có bản sửa | Tìm điểm nghẽn phân công, điều tra hoặc triển khai |
| Reopen rate | Tỷ lệ defect bị mở lại | Đánh giá chất lượng phân tích, sửa lỗi và tiêu chí xác minh |
| Escape rate | Defect được phát hiện sau khi phát hành so với tổng defect trong phạm vi đo | Đánh giá hiệu quả kiểm thử trước phát hành |
| Aging by severity | Tuổi của defect đang mở theo mức độ nghiêm trọng | Xác định lỗi quan trọng bị tồn đọng |
| Duplicate rate | Tỷ lệ ticket trùng | Cải thiện tìm kiếm, quy tắc ghi nhận và triage |
| Verification lead time | Thời gian từ Resolved đến Verified/Closed | Phát hiện chậm trễ trong retest và regression |

Định nghĩa rõ mẫu số, khoảng thời gian và cách xử lý ticket reopened hoặc duplicate trước khi so sánh số liệu. Ví dụ, `time to resolve` có thể tính đến khi developer chuyển Resolved, trong khi `time to close` tính đến khi QA xác nhận. Hai chỉ số trả lời hai câu hỏi khác nhau.

## 15. Ví dụ xuyên suốt vòng đời

Giả sử UI test phát hiện người dùng có vai trò biên tập không thể lưu hồ sơ khi tên hiển thị chứa ký tự tiếng Việt có dấu.

1. **Phát hiện:** test ghi nhận run ID, browser, build, locale, vai trò, dữ liệu đầu vào, expected/actual và screenshot.
2. **Ghi nhận:** QA tạo ticket với các bước tái hiện rõ ràng, liên kết report và request ID.
3. **Triage:** nhóm xác nhận lỗi tái hiện trên build hiện tại, ảnh hưởng đến người dùng biên tập và gán severity/priority theo tiêu chí đã thống nhất.
4. **Phân công:** ticket được giao cho owner của API hoặc lớp xử lý dữ liệu hồ sơ.
5. **Điều tra:** log cho thấy request bị từ chối vì bước chuẩn hóa chuỗi xử lý sai Unicode; giả thuyết được xác nhận bằng payload đã làm sạch và mã nguồn.
6. **Sửa:** kỹ sư điều chỉnh xử lý Unicode, bổ sung unit test cho ký tự có dấu và integration test cho request lưu hồ sơ.
7. **Retest:** QA chạy lại đúng kịch bản trên build có bản sửa và xác nhận hồ sơ được lưu.
8. **Regression:** chạy thêm các test liên quan đến validation, tìm kiếm, hiển thị tên và các browser được hỗ trợ.
9. **Đóng:** QA lưu run, artifact, build và kết luận; ticket chuyển Closed.

Nếu retest vẫn thất bại trên một browser, defect được mở lại với browser version và trace mới. Nếu chỉ một phần dữ liệu cũ bị ảnh hưởng, cần thêm bước kiểm tra migration hoặc xử lý dữ liệu; không đóng chỉ dựa trên luồng tạo mới.

## 16. Checklist vận hành

- [ ] Failure đã được phân biệt với defect sản phẩm và sự cố môi trường.
- [ ] Ticket có bước tái hiện, expected/actual, môi trường và bằng chứng.
- [ ] Severity và priority được đánh giá riêng, có lý do.
- [ ] Có owner và bước tiếp theo rõ ràng.
- [ ] Nguyên nhân gốc được ghi cùng bằng chứng, không chỉ ghi triệu chứng.
- [ ] Bản sửa liên kết với commit/PR, build và kiểm tra CI.
- [ ] Retest dùng điều kiện gây lỗi hoặc môi trường tương đương đã được giải thích.
- [ ] Regression bao phủ component và luồng có nguy cơ bị ảnh hưởng.
- [ ] Attempt lỗi ban đầu và artifact vẫn được giữ lại khi retry thành công.
- [ ] Ticket chỉ đóng sau khi có xác nhận và bằng chứng.
- [ ] Reopen, duplicate, rejected hoặc deferred có lý do và liên kết phù hợp.
- [ ] Metrics có định nghĩa thống nhất và được xem xét định kỳ.

Quản lý defect hiệu quả là một vòng khép kín từ bằng chứng đến quyết định và xác nhận. Khi mỗi bước có owner, tiêu chí chuyển trạng thái và dữ liệu truy vết rõ ràng, nhóm có thể xử lý lỗi theo mức ảnh hưởng, xác minh bản sửa một cách đáng tin cậy và giảm nguy cơ defect quay lại sau phát hành.
