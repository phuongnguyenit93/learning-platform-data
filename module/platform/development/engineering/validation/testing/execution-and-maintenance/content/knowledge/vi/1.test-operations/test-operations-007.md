# Kiểm thử thủ công và tự động phối hợp trong cùng chu trình

Một sản phẩm có thể vượt qua bộ kiểm thử tự động nhưng vẫn gây khó hiểu cho người dùng; ngược lại, một lượt kiểm thử thủ công thành công không bảo đảm rằng thay đổi mới sẽ không làm hỏng chức năng đã ổn định. Vì vậy, nhóm phát triển cần tổ chức kiểm thử thủ công và tự động như hai cách thu thập bằng chứng trong cùng một chu trình chất lượng.

Kiểm thử thủ công giúp con người khám phá hành vi, đánh giá trải nghiệm và nhận ra những tình huống chưa được mô tả đầy đủ. Kiểm thử tự động thực thi nhanh, lặp lại được và cung cấp tín hiệu sớm khi một hành vi đã biết bị thay đổi. Hai cách làm này có hiệu quả khi dùng chung mục tiêu, dữ liệu, môi trường, mã định danh, tiêu chí hoàn thành và quy trình xử lý lỗi.

Sau bài học, người học có thể:

- Chọn phần việc phù hợp cho kiểm thử thủ công, tự động hoặc kết hợp.
- Tổ chức một lượt kiểm thử có thể tái lập từ chuẩn bị đến kết luận.
- Kết hợp kết quả CI/CD với hoạt động kiểm thử có định hướng của con người.
- Thu thập bằng chứng và truy vết từ yêu cầu đến lần chạy, lỗi và bản sửa.
- Phân loại thất bại, xử lý flaky test và duy trì bộ kiểm thử theo thời gian.

## 1. Vai trò của kiểm thử thủ công và kiểm thử tự động

**Kiểm thử thủ công** là hoạt động người kiểm thử trực tiếp thao tác hoặc quan sát hệ thống, so sánh kết quả với kỳ vọng và dùng phán đoán chuyên môn để khám phá thêm. Hoạt động này bao gồm kiểm thử theo kịch bản, kiểm thử thăm dò (exploratory testing), đánh giá khả năng sử dụng và xác nhận các tình huống khó mô tả thành một khẳng định máy có thể kiểm tra.

**Kiểm thử tự động** dùng mã hoặc công cụ để chuẩn bị dữ liệu, thực hiện thao tác, kiểm tra kết quả và ghi nhận báo cáo. Nó đặc biệt hữu ích cho những hành vi có kỳ vọng rõ ràng, cần chạy thường xuyên hoặc cần xác nhận trên nhiều cấu hình. Một bài kiểm thử tự động vẫn cần người thiết kế, xem xét, bảo trì và diễn giải kết quả.

| Khía cạnh | Thủ công | Tự động |
|---|---|---|
| Thế mạnh | Khám phá, quan sát ngữ cảnh, đánh giá trải nghiệm và tình huống bất ngờ | Lặp lại nhanh, nhất quán, chạy thường xuyên và tích hợp vào pipeline |
| Phù hợp | Tính năng mới, yêu cầu còn mơ hồ, luồng ít chạy, kiểm tra cảm nhận hoặc khả năng sử dụng | Hồi quy ổn định, luồng quan trọng, kiểm tra dữ liệu và hợp đồng, nhiều biến thể có quy tắc rõ |
| Giới hạn | Tốn thời gian, kết quả có thể khác giữa người chạy, khó mở rộng số lần lặp | Có chi phí xây dựng và bảo trì; chỉ kiểm tra điều đã được lập trình; có thể báo lỗi giả |
| Bằng chứng thường có | Ghi chú phiên kiểm thử, bước tái hiện, ảnh hoặc video, nhận xét của người kiểm thử | Log, assertion, báo cáo, ảnh chụp, trace, phiên bản build và kết quả từng bước |

Không nên quyết định tự động hóa chỉ vì một thao tác có thể được điều khiển bằng script. Hãy xem xét mức độ quan trọng của chức năng, tần suất chạy, độ ổn định của kỳ vọng, chi phí tạo dữ liệu, độ tin cậy của môi trường và chi phí bảo trì. Một kịch bản ít chạy, giao diện còn thay đổi liên tục và cần đánh giá cảm nhận có thể phù hợp với kiểm thử thủ công. Một quy tắc tính phí quan trọng, chạy ở mọi lần thay đổi và có kết quả xác định thường là ứng viên tốt cho tự động hóa.

## 2. Thiết kế một chiến lược phối hợp

Chiến lược kiểm thử bắt đầu từ rủi ro và yêu cầu, không bắt đầu từ danh sách công cụ. Với mỗi yêu cầu hoặc thay đổi, nhóm cần trả lời:

1. Hành vi nào phải đúng và điều gì được xem là sai?
2. Người dùng hoặc hệ thống nào chịu ảnh hưởng nếu hành vi lỗi?
3. Những điều kiện, dữ liệu và cấu hình nào làm thay đổi kết quả?
4. Phần nào cần con người khám phá hoặc đánh giá?
5. Phần nào cần được kiểm tra tự động mỗi khi mã thay đổi?
6. Bằng chứng nào đủ để người khác xác minh kết luận?

### Chọn cách kiểm thử theo đặc tính của tình huống

| Đặc tính của kiểm tra | Cách tiếp cận nên cân nhắc | Ví dụ |
|---|---|---|
| Quy tắc rõ, kết quả xác định, chạy thường xuyên | Tự động | Tính tổng đơn hàng, phân quyền API, kiểm tra schema |
| Luồng nghiệp vụ quan trọng, ít thay đổi, cần hồi quy | Tự động ở lớp phù hợp; có thể bổ sung kiểm tra thủ công theo rủi ro | Đăng nhập, tạo đơn, hoàn tiền |
| Tính năng mới hoặc yêu cầu chưa rõ | Thủ công thăm dò trước; tự động hóa các hành vi đã ổn định | Trình chỉnh sửa nội dung mới |
| Cảm nhận, khả năng sử dụng, mức độ dễ hiểu | Thủ công có tiêu chí đánh giá | Khả năng tìm nút tiếp tục, thông báo lỗi có dễ hiểu không |
| Nhiều tổ hợp dữ liệu hoặc cấu hình | Tự động cho các quy tắc có thể xác định; thủ công lấy mẫu các trường hợp rủi ro | Thuế theo khu vực, quyền theo vai trò |
| Phụ thuộc thiết bị hoặc môi trường đặc thù | Kết hợp tự động và kiểm tra trực tiếp trên thiết bị mục tiêu | Cảm ứng, camera, thông báo hệ điều hành |

Nên ưu tiên tự động hóa những kiểm tra có giá trị lặp lại cao và có thể duy trì ổn định. Không cần tự động hóa mọi bước trong một kịch bản. Ví dụ, có thể tự động tạo tài khoản và dữ liệu đơn hàng, sau đó để người kiểm thử đánh giá giao diện và thông điệp hiển thị. Cách phối hợp này giảm thời gian chuẩn bị mà vẫn giữ được phần phán đoán của con người.

### Dùng chung mã định danh và quan hệ truy vết

Mỗi yêu cầu, kịch bản, lần chạy và lỗi cần có mã định danh hoặc liên kết rõ ràng. Một cấu trúc tối thiểu có thể gồm:

- `REQ-...`: yêu cầu hoặc tiêu chí chấp nhận.
- `TC-...`: trường hợp kiểm thử, bất kể được chạy thủ công hay tự động.
- `RUN-...`: một lần thực thi cụ thể.
- `DEF-...`: lỗi được ghi nhận.
- Mã commit hoặc build: phiên bản phần mềm được kiểm tra.

Ví dụ, `TC-CHECKOUT-021` có thể liên kết tới `REQ-CHECKOUT-004`, được chạy trong `RUN-2026-12-11-018` trên build `build-1842`, và nếu thất bại thì liên kết tới `DEF-392`. Nhờ đó, người đọc có thể lần theo yêu cầu, cách kiểm tra, môi trường, bằng chứng và lịch sử xử lý.

Không cần một công cụ duy nhất để lưu tất cả thông tin. Điều quan trọng là các hệ thống có thể liên kết bằng mã ổn định, và báo cáo cuối cùng giữ lại đủ ngữ cảnh để truy vết.

## 3. Chu trình phối hợp từ chuẩn bị đến kết luận

Một chu trình điển hình có thể được tổ chức như sau. Tùy loại thay đổi, hoạt động thủ công có thể diễn ra trước, sau hoặc xen kẽ với các lượt tự động; các bước chuẩn bị, ghi nhận và xử lý kết quả vẫn phải nhất quán.

```mermaid
flowchart TD
    A[Tiếp nhận yêu cầu và thay đổi] --> B[Đánh giá rủi ro, tiêu chí chấp nhận và phạm vi]
    B --> C[Chọn kiểm thử thủ công, tự động hoặc kết hợp]
    C --> D[Chuẩn bị môi trường, cấu hình và dữ liệu]
    D --> E[Chạy kiểm tra tự động phù hợp]
    D --> F[Thực hiện kiểm thử thủ công có định hướng]
    E --> G[Thu thập và hợp nhất bằng chứng]
    F --> G
    G --> H{Kết quả có đạt tiêu chí?}
    H -->|Không| I[Phân loại thất bại và ghi nhận defect]
    I --> J[Sửa lỗi và xác nhận bản sửa]
    J --> K[Retest và chạy hồi quy liên quan]
    K --> G
    H -->|Có| L[Đánh giá rủi ro còn lại và quyết định phát hành]
    L --> M[Theo dõi sau phát hành và cập nhật bộ kiểm thử]
```

### 3.1. Lập phạm vi và tiêu chí kiểm thử

Đọc yêu cầu, tiêu chí chấp nhận, thiết kế liên quan và lịch sử lỗi để xác định phạm vi. Chia phạm vi thành các hành vi có thể quan sát được. Với mỗi hành vi, ghi rõ điều kiện đầu vào, thao tác, kết quả mong đợi và dữ liệu cần thiết.

Một trường hợp kiểm thử tốt cần đủ cụ thể để người khác thực hiện lại. Tránh mô tả như “kiểm tra thanh toán hoạt động”. Hãy viết rõ loại tài khoản, trạng thái giỏ hàng, phương thức thanh toán, số tiền, thao tác và trạng thái đơn hàng mong đợi.

Với kiểm thử thủ công thăm dò, tạo **charter** (mục tiêu và phạm vi khám phá), ví dụ: “Khám phá cách trang thanh toán xử lý việc mất kết nối sau khi người dùng xác nhận đơn”. Charter cho phép người kiểm thử linh hoạt quan sát nhưng vẫn có mục tiêu và giới hạn rõ.

Với kiểm thử tự động, xác định lớp kiểm tra phù hợp. Kiểm tra đơn vị hoặc thành phần thường nhanh và cô lập; kiểm tra API hoặc tích hợp xác nhận hợp đồng giữa các thành phần; kiểm tra giao diện đầu cuối xác nhận một luồng thực tế nhưng thường chậm và nhạy với thay đổi giao diện. Không đẩy mọi khẳng định xuống kiểm thử giao diện nếu có thể xác nhận đáng tin cậy ở lớp thấp hơn.

### 3.2. Chuẩn bị môi trường và cấu hình

Trước khi chạy, xác nhận môi trường phản ánh đúng mục tiêu kiểm thử. Ghi nhận tối thiểu:

- Môi trường và địa chỉ dịch vụ được sử dụng.
- Phiên bản ứng dụng, commit, build hoặc image.
- Phiên bản phụ thuộc quan trọng và cấu hình triển khai.
- Feature flag, quyền truy cập, vai trò và tích hợp bên ngoài có liên quan.
- Trình duyệt, hệ điều hành, thiết bị hoặc độ phân giải nếu chúng ảnh hưởng kết quả.
- Múi giờ, locale, đồng hồ hệ thống và các thiết lập có thể ảnh hưởng dữ liệu.

Kiểm tra tình trạng môi trường trước khi quy kết lỗi cho sản phẩm: dịch vụ có sẵn sàng không, kết nối tới cơ sở dữ liệu có hoạt động không, tài khoản kiểm thử có đúng quyền không, và các phụ thuộc giả lập hoặc bên thứ ba có đúng trạng thái không. Nếu môi trường không đạt điều kiện, ghi nhận sự cố môi trường và dừng những kiểm tra phụ thuộc vào nó.

Tách cấu hình khỏi mã kiểm thử. Không ghi khóa bí mật, mật khẩu hoặc token thật vào repository, log hay ảnh chụp. Dùng kho bí mật hoặc cơ chế cấp thông tin xác thực của nền tảng CI/CD. Mỗi lần chạy nên biết cấu hình nào đã được áp dụng mà không làm lộ giá trị nhạy cảm.

### 3.3. Chuẩn bị và quản lý dữ liệu kiểm thử

Dữ liệu cần phù hợp với mục tiêu, có thể tái tạo và không gây xung đột giữa các lượt chạy. Ưu tiên dữ liệu seed có phiên bản, factory tạo dữ liệu hoặc API hỗ trợ thiết lập trạng thái. Ghi rõ dữ liệu đầu vào và trạng thái ban đầu thay vì dựa vào một tài khoản dùng chung mà nhiều người hoặc job cùng thay đổi.

Một số nguyên tắc hữu ích:

- Dùng dữ liệu tổng hợp hoặc đã ẩn danh; tránh đưa dữ liệu cá nhân và dữ liệu sản xuất vào môi trường kiểm thử nếu chưa có cơ chế bảo vệ được phê duyệt.
- Tạo dữ liệu riêng cho mỗi lần chạy hoặc mỗi worker song song bằng mã định danh duy nhất.
- Làm cho bước chuẩn bị có thể chạy lại an toàn; ghi rõ cách dọn dẹp dữ liệu sau kiểm thử.
- Kiểm tra cả dữ liệu hợp lệ, không hợp lệ, biên và trạng thái chuyển tiếp.
- Không phụ thuộc vào thứ tự chạy của các bài kiểm thử hoặc dữ liệu còn sót từ lần trước.

Nếu bài kiểm thử cần một đơn hàng đang chờ thanh toán, bước chuẩn bị phải tạo đúng trạng thái đó và lưu lại mã đơn. Nếu một lượt chạy thất bại, người khác có thể dùng mã lần chạy để tìm dữ liệu tương ứng hoặc tạo lại trạng thái ban đầu.

### 3.4. Thực thi tự động và thủ công trong cùng đợt

Trong CI/CD, nên chạy các kiểm tra nhanh và có tín hiệu rõ ở giai đoạn sớm, chẳng hạn lint, unit test, kiểm tra hợp đồng hoặc smoke test. Các bộ hồi quy lớn hơn có thể chạy theo lịch, trên nhánh tích hợp hoặc trước phát hành tùy thời gian và rủi ro. Pipeline cần công bố kết quả, log và bằng chứng ngay cả khi một bước thất bại.

Người kiểm thử dùng cùng build, dữ liệu và cấu hình mục tiêu để thực hiện các kịch bản thủ công hoặc phiên khám phá. Khi phát hiện hành vi bất thường, ghi lại bước thao tác, điều kiện, thời điểm, mã đối tượng và bằng chứng. Nếu có thể, liên kết phiên kiểm thử với cùng mã thay đổi hoặc mã đợt chạy CI.

Không nên giả định rằng một lượt tự động thành công có nghĩa là đã kiểm tra mọi khía cạnh của tính năng. Tự động hóa xác nhận các khẳng định đã định nghĩa. Người kiểm thử cần dùng kết quả đó để tập trung khám phá vùng rủi ro còn lại, chẳng hạn cách hệ thống phản ứng khi người dùng thao tác nhanh, nhập dữ liệu bất thường hoặc gián đoạn một luồng.

Để tránh hai nhóm tạo ra kết quả khó so sánh, hãy thống nhất:

- Cùng phiên bản build và cùng môi trường mục tiêu, hoặc ghi rõ khác biệt.
- Cùng định nghĩa dữ liệu và trạng thái ban đầu.
- Cùng mã yêu cầu và trường hợp kiểm thử khi chúng kiểm tra một hành vi.
- Cách ghi nhận kết quả `PASS`, `FAIL`, `BLOCKED` hoặc `NOT RUN`.
- Cách đính kèm bằng chứng và liên kết defect.

### 3.5. Thu thập bằng chứng và tổng hợp kết quả

Một kết quả chỉ hữu ích khi người khác có thể hiểu nó được tạo ra trong điều kiện nào. Mỗi lần chạy nên có mã duy nhất và lưu các thông tin sau:

| Nhóm thông tin | Nội dung cần ghi |
|---|---|
| Nhận diện | Run ID, test ID, người hoặc job thực thi, thời điểm bắt đầu và kết thúc |
| Phiên bản | Commit, build, phiên bản ứng dụng và cấu hình triển khai |
| Điều kiện | Môi trường, thiết bị hoặc trình duyệt, feature flag, dữ liệu và trạng thái ban đầu |
| Kết quả | Pass, fail, blocked hoặc not run; bước thất bại; kết quả thực tế và mong đợi |
| Bằng chứng | Log, ảnh, video, trace, request/response đã lọc dữ liệu nhạy cảm, báo cáo kiểm thử |
| Truy vết | Requirement ID, test ID, defect ID và liên kết tới thay đổi liên quan |

Với kiểm thử thủ công, ghi lại bước tái hiện và điều quan sát được. Với kiểm thử tự động, lưu log và báo cáo có tên bài kiểm thử, thời lượng, assertion thất bại và trace khi có. Chỉ thu thập dữ liệu cần thiết; che token, thông tin cá nhân và dữ liệu bí mật trước khi lưu hoặc chia sẻ bằng chứng.

Kết quả của cả hai hình thức cần được tổng hợp theo yêu cầu hoặc rủi ro. Một báo cáo chỉ có tỷ lệ pass chung có thể che khuất một kiểm tra quan trọng đang bị bỏ qua. Hãy làm rõ kiểm tra nào đã chạy, kiểm tra nào bị chặn, vùng nào chưa được bao phủ và lý do.

## 4. Phân tích thất bại và quản lý defect

Khi một kiểm tra thất bại, chưa nên kết luận ngay đó là lỗi sản phẩm. Hãy phân loại nguyên nhân dựa trên bằng chứng và thử tái hiện có kiểm soát.

| Nhóm thất bại | Dấu hiệu thường gặp | Hướng xử lý |
|---|---|---|
| Defect sản phẩm | Kết quả thực tế sai trong điều kiện hợp lệ; có thể tái hiện trên build xác định | Ghi defect, mô tả tác động và cung cấp bước tái hiện |
| Lỗi môi trường | Dịch vụ không sẵn sàng, kết nối lỗi, phụ thuộc ngoài gặp sự cố | Ghi nhận môi trường, khôi phục điều kiện rồi chạy lại phần bị ảnh hưởng |
| Lỗi dữ liệu hoặc cấu hình | Tài khoản sai quyền, seed thiếu, feature flag không đúng | Sửa dữ liệu/cấu hình, xác minh trạng thái đầu vào và chạy lại |
| Lỗi mã kiểm thử | Selector lỗi thời, assertion sai, setup hoặc cleanup sai | Sửa bài kiểm thử, xác minh khẳng định và chạy lại trên build phù hợp |
| Flaky test | Cùng mã và điều kiện nhưng kết quả thay đổi giữa các lần chạy | Điều tra nguồn không xác định, giảm phụ thuộc thời gian và trạng thái dùng chung |

### Ghi nhận defect có thể hành động được

Một defect nên chứa:

1. Tiêu đề mô tả hành vi sai và điều kiện quan trọng.
2. Môi trường, build hoặc commit, cấu hình và dữ liệu liên quan.
3. Điều kiện tiên quyết và các bước tái hiện tuần tự.
4. Kết quả mong đợi và kết quả thực tế.
5. Bằng chứng như ảnh, log, trace hoặc mã đối tượng.
6. Mức độ ảnh hưởng, phạm vi người dùng và tần suất xảy ra nếu đã biết.
7. Liên kết tới requirement, test case, run ID và thay đổi liên quan.

Phân biệt **severity** (mức độ nghiêm trọng của tác động) với **priority** (thứ tự cần xử lý). Một lỗi có thể có severity cao nhưng cần đánh giá thêm phạm vi triển khai; một lỗi có severity thấp vẫn có thể được ưu tiên nếu cản trở một mốc phát hành hoặc ảnh hưởng nhiều người dùng.

Không tạo defect chỉ từ một thông báo đỏ mà chưa xem xét ngữ cảnh. Nếu chưa xác định được nguyên nhân, ghi rõ điều đã biết, điều chưa biết và bước tiếp theo để tái hiện. Khi có nhiều lỗi cùng nguyên nhân gốc, liên kết các trường hợp liên quan để tránh tạo các bản ghi trùng lặp.

### Retest và hồi quy sau khi sửa lỗi

**Retest** xác nhận đúng lỗi đã được sửa: chạy lại trường hợp từng thất bại với điều kiện tương đương và kiểm tra kết quả mong đợi. **Regression testing** kiểm tra những chức năng liên quan để phát hiện tác động ngoài dự kiến của bản sửa.

Một quy trình phù hợp gồm:

1. Xác định build chứa bản sửa và điều kiện tái hiện defect.
2. Khôi phục dữ liệu hoặc trạng thái ban đầu.
3. Chạy lại trường hợp gây lỗi; lưu kết quả và bằng chứng mới.
4. Chạy các kiểm tra liên quan theo vùng ảnh hưởng, chẳng hạn cùng API, thành phần, quyền hoặc luồng nghiệp vụ.
5. Chạy smoke test hoặc bộ hồi quy rộng hơn theo tiêu chí phát hành.
6. Cập nhật defect với build đã xác minh, kết quả retest và các liên kết cần thiết.

Nếu lỗi có thể tái hiện ổn định và có kỳ vọng rõ, hãy bổ sung hoặc cập nhật kiểm thử tự động ở lớp phù hợp để ngăn lỗi quay lại. Nếu nguyên nhân liên quan tới trải nghiệm hoặc một tình huống chỉ có thể đánh giá bằng con người, giữ lại hướng dẫn kiểm thử thủ công và bằng chứng cần thiết. Một bản sửa chỉ được xem là đã xác minh khi kiểm tra đúng lỗi và đánh giá hồi quy cần thiết đều có kết quả rõ ràng.

## 5. Xử lý flaky test và duy trì bộ kiểm thử

**Flaky test** là bài kiểm thử có thể cho kết quả khác nhau dù mã nguồn và điều kiện được cho là giống nhau. Flaky test làm giảm niềm tin vào pipeline: nhóm có thể bỏ qua cảnh báo thật, lãng phí thời gian chạy lại hoặc trì hoãn phát hành vì tín hiệu không ổn định.

Các nguyên nhân phổ biến gồm:

- Phụ thuộc vào thời gian chờ cố định thay vì chờ điều kiện thực sự xảy ra.
- Dữ liệu hoặc tài khoản được nhiều bài kiểm thử dùng chung.
- Bài kiểm thử phụ thuộc vào thứ tự chạy, trạng thái còn sót hoặc cleanup không đầy đủ.
- Job chạy song song tranh chấp tài nguyên hoặc đối tượng dữ liệu.
- Dịch vụ bên ngoài, mạng hoặc môi trường có độ trễ biến động.
- Selector giao diện dựa vào vị trí hoặc cấu trúc dễ thay đổi.
- Đồng hồ, múi giờ, random seed hoặc dữ liệu thời gian không được kiểm soát.

Khi gặp flaky test:

1. Ghi lại run ID, build, worker, thời điểm, dữ liệu và bằng chứng của cả lần pass lẫn fail.
2. Thử tái hiện trong cùng điều kiện; thay đổi từng yếu tố một để khoanh vùng nguyên nhân.
3. Kiểm tra tính cô lập, setup/cleanup, đồng bộ bất đồng bộ, dữ liệu dùng chung và phụ thuộc bên ngoài.
4. Sửa nguyên nhân gốc, ví dụ dùng điều kiện chờ rõ ràng, dữ liệu riêng cho mỗi worker hoặc giả lập phụ thuộc ngoài.
5. Chạy lại nhiều lần trong điều kiện đại diện và theo dõi tỷ lệ ổn định sau sửa.

Retry có giới hạn có thể giúp thu thập thêm bằng chứng, nhưng không nên biến một lần chạy lại thành kết quả pass mà không lưu lần fail ban đầu. Nếu cần tạm cách ly một bài kiểm thử để pipeline tiếp tục, phải ghi owner, lý do, defect theo dõi và thời hạn xem xét. Bài bị cách ly vẫn là một khoảng trống chất lượng cần được hiển thị trong báo cáo.

### Bảo trì test suite trong CI/CD

Bộ kiểm thử là một phần của sản phẩm kỹ thuật và cần được bảo trì như mã nguồn. Nhóm nên định kỳ:

- Loại bỏ hoặc hợp nhất các bài trùng lặp nhưng vẫn giữ độ bao phủ rủi ro cần thiết.
- Cập nhật test khi yêu cầu thay đổi và liên kết thay đổi đó với requirement.
- Ưu tiên selector ổn định, API kiểm thử rõ ràng và helper dùng chung có trách nhiệm.
- Giữ setup và cleanup độc lập, an toàn khi chạy song song và chạy lại.
- Theo dõi thời gian chạy, tỷ lệ flaky, lỗi môi trường, bài bị bỏ qua và bài bị cách ly.
- Gán người hoặc nhóm chịu trách nhiệm cho các bộ kiểm thử quan trọng.
- Xem lại log và bằng chứng để bảo đảm vẫn đủ thông tin chẩn đoán nhưng không lưu dữ liệu nhạy cảm.

Thiết kế pipeline theo tầng giúp cân bằng tốc độ và phạm vi. Ví dụ, pull request có thể chạy kiểm tra tĩnh, unit test, kiểm tra API nhanh và một số smoke test thiết yếu. Pipeline tích hợp hoặc chạy theo lịch có thể thực thi bộ hồi quy rộng hơn. Trước phát hành, nhóm bổ sung kiểm thử thủ công có định hướng ở các vùng rủi ro và xác nhận những điều khó tự động hóa. Ngưỡng chặn pipeline cần dựa trên mức độ quan trọng và chính sách chất lượng đã thống nhất; không nên chỉ dựa vào một tỷ lệ pass tổng quát.

## 6. Ví dụ: phối hợp kiểm thử cho luồng thanh toán đơn hàng

Giả sử nhóm thay đổi cách áp dụng mã giảm giá trong quy trình thanh toán. Yêu cầu `REQ-CHECKOUT-004` quy định rằng mã hợp lệ được trừ đúng số tiền, mã hết hạn bị từ chối với thông báo phù hợp và đơn hàng không được tạo hai lần khi người dùng gửi yêu cầu lặp.

### Xác định phạm vi

| Trường hợp | Hình thức chính | Lý do |
|---|---|---|
| Tính mức giảm và tổng tiền theo quy tắc | Tự động ở unit/API | Kết quả xác định, nhiều trường hợp biên và cần chạy thường xuyên |
| API từ chối mã hết hạn hoặc không đủ điều kiện | Tự động ở API/integration | Cần kiểm tra mã trạng thái, nội dung phản hồi và trạng thái đơn |
| Luồng thanh toán chính từ giỏ hàng đến xác nhận | Tự động smoke ở giao diện hoặc API tùy phạm vi | Đây là luồng quan trọng cần tín hiệu hồi quy nhanh |
| Người dùng thay đổi mã giảm giá liên tục hoặc quay lại trang trước | Thủ công thăm dò, sau đó tự động hóa các lỗi ổn định | Cần khám phá tương tác và trạng thái chuyển tiếp |
| Thông báo khi mã không hợp lệ có dễ hiểu không | Thủ công | Cần đánh giá cách diễn đạt và khả năng hiểu của người dùng |
| Gửi yêu cầu thanh toán lặp khi mạng chậm | Kết hợp | Tự động kiểm tra tính idempotent; thủ công khám phá phản hồi và trạng thái giao diện |

### Thực hiện một đợt kiểm thử

**Bước 1 — Chuẩn bị.** Nhóm chọn build cần xác minh, triển khai lên staging, kiểm tra dịch vụ thanh toán giả lập, bật đúng feature flag và tạo dữ liệu giỏ hàng có sản phẩm còn tồn kho. Mỗi lần chạy dùng một mã khách hàng và mã đơn riêng. Thông tin build, cấu hình, dữ liệu seed và run ID được lưu trong báo cáo.

**Bước 2 — Chạy tự động trong CI.** Khi pull request được tạo, pipeline chạy unit test cho quy tắc tính giảm giá, API test cho mã hợp lệ/hết hạn và smoke test cho luồng tạo đơn. Nếu một kiểm tra thất bại, pipeline lưu log, phản hồi API đã lọc dữ liệu nhạy cảm và trace liên quan. Kết quả được liên kết với commit và `REQ-CHECKOUT-004`.

**Bước 3 — Kiểm thử thủ công có mục tiêu.** Người kiểm thử dùng cùng build trên staging để thử thay đổi mã giảm giá sau khi cập nhật giỏ hàng, quay lại trang thanh toán, làm mới trang và mô phỏng kết nối chậm. Người kiểm thử đánh giá thông báo, trạng thái nút xác nhận và việc người dùng có hiểu đơn hàng đã được tạo hay chưa. Mỗi phát hiện có bước tái hiện và bằng chứng.

**Bước 4 — Phân tích.** Nếu API test cho kết quả đúng nhưng giao diện hiển thị tổng tiền cũ sau khi thay mã, nhóm kiểm tra xem dữ liệu đầu vào, cache và trạng thái giao diện có nhất quán không. Nếu có thể tái hiện trên build xác định, tạo defect liên kết tới test case và run ID. Nếu nguyên nhân là dữ liệu seed sai, sửa dữ liệu và chạy lại mà không ghi nhầm thành defect sản phẩm.

**Bước 5 — Xác minh bản sửa.** Sau khi sửa, chạy lại trường hợp gây lỗi trên cùng điều kiện, sau đó chạy hồi quy cho tính tổng tiền, mã hết hạn, tạo đơn và chống gửi lặp. Cập nhật kết quả retest, bằng chứng và build chứa bản sửa vào defect. Nếu lỗi có thể tái hiện ổn định, bổ sung một kiểm tra tự động ở lớp phù hợp.

### Ví dụ bản ghi lần chạy

```yaml
run_id: RUN-2026-12-11-018
requirement_id: REQ-CHECKOUT-004
test_id: TC-CHECKOUT-021
build: build-1842
commit: 7f3a2c1
environment: staging
configuration:
  payment_provider: sandbox
  checkout_coupon_v2: enabled
test_data:
  seed: checkout-seed-17
  order_id: order-test-018
execution:
  mode: combined
  automated_result: PASS
  manual_result: FAIL
  overall_result: FAIL
evidence:
  - pipeline-report
  - sanitized-api-log
  - checkout-screen-recording
defect_id: DEF-392
```

Đây là cấu trúc minh họa; tên trường có thể thay đổi theo công cụ của nhóm. Bản ghi cần giúp người khác tìm được đúng lần chạy, phiên bản, cấu hình, dữ liệu, kết quả và bằng chứng. Trong thực tế, không đưa token hoặc dữ liệu cá nhân vào trường cấu hình hay tệp báo cáo.

## 7. Tiêu chí hoàn tất một chu trình kiểm thử

Trước khi kết thúc đợt kiểm thử, người phụ trách nên xác nhận:

- Phạm vi và tiêu chí chấp nhận đã được xác định; các rủi ro chính có kiểm tra tương ứng.
- Môi trường, build, cấu hình và dữ liệu của các lần chạy được ghi lại.
- Kết quả thủ công và tự động được tổng hợp theo yêu cầu hoặc trường hợp kiểm thử.
- Mỗi kết quả fail hoặc blocked có phân loại, người phụ trách và bước tiếp theo.
- Defect có bước tái hiện, kết quả mong đợi/thực tế và bằng chứng đủ dùng.
- Lỗi đã sửa được retest; hồi quy được chọn theo vùng ảnh hưởng và rủi ro.
- Flaky test, bài bị cách ly và khoảng trống kiểm thử được hiển thị rõ.
- Báo cáo giữ được liên kết giữa yêu cầu, test, run, build, defect và thay đổi.
- Quyết định phát hành nêu rõ kết quả đạt, rủi ro còn lại và người chịu trách nhiệm chấp nhận rủi ro đó.

Một chu trình không nhất thiết kết thúc bằng tất cả bài kiểm thử đều pass. Có thể có bài bị chặn do môi trường hoặc một rủi ro chưa thể kiểm tra trong đợt hiện tại. Điều cần thiết là trạng thái đó được công khai, có lý do, có đánh giá tác động và có quyết định tiếp theo rõ ràng.

## 8. Chỉ số giúp cải thiện cách phối hợp

Chỉ số nên giúp nhóm phát hiện điểm nghẽn và cải thiện độ tin cậy, không dùng để tạo áp lực chạy thật nhiều bài kiểm thử.

| Chỉ số | Câu hỏi mà chỉ số giúp trả lời | Cách diễn giải |
|---|---|---|
| Thời gian phản hồi của pipeline | Nhóm nhận tín hiệu sớm hay muộn? | Xem theo từng tầng kiểm thử và xu hướng thời gian chạy |
| Tỷ lệ flaky | Bao nhiêu lần chạy cho kết quả không ổn định? | Phân tích theo bài, môi trường và worker; không chỉ nhìn tỷ lệ toàn bộ |
| Tỷ lệ lỗi được xác nhận là defect sản phẩm | Tín hiệu kiểm thử có hữu ích không? | Đọc cùng với lỗi môi trường, lỗi test và lỗi dữ liệu |
| Thời gian từ phát hiện đến xác minh bản sửa | Quy trình triage và retest có bị nghẽn? | Tách thời gian chờ, thời gian sửa và thời gian xác minh |
| Tỷ lệ bài bị bỏ qua hoặc cách ly | Bộ kiểm thử có khoảng trống đang tích tụ? | Theo dõi owner, lý do và thời hạn xử lý |
| Độ bao phủ yêu cầu theo rủi ro | Yêu cầu quan trọng đã có bằng chứng chưa? | Đánh giá chất lượng liên kết và mức độ phù hợp, không chỉ đếm số test |

Không nên tối ưu một chỉ số đơn lẻ. Ví dụ, giảm thời gian pipeline bằng cách bỏ các kiểm tra quan trọng có thể làm tăng rủi ro phát hành. Tăng số lượng test mà không quản lý tính ổn định có thể khiến nhóm mất niềm tin vào kết quả. Hãy kết hợp số liệu với đánh giá chất lượng và bối cảnh của từng thay đổi.

## 9. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Tự động hóa toàn bộ kịch bản giao diện | Suite chậm, dễ vỡ và khó chẩn đoán | Chuyển các khẳng định phù hợp xuống unit/API/integration; giữ UI test cho luồng giá trị cao |
| Chạy thủ công mà không ghi build và dữ liệu | Người khác không thể tái hiện | Ghi run ID, phiên bản, điều kiện đầu vào và bằng chứng ngay khi thực hiện |
| Dùng chung tài khoản hoặc dữ liệu cho job song song | Các lần chạy tác động lẫn nhau | Tạo dữ liệu riêng, cô lập namespace và cleanup có kiểm soát |
| Retry cho đến khi test pass | Che giấu lỗi thật và flaky test | Giới hạn retry, giữ lại kết quả ban đầu và điều tra nguyên nhân |
| Chỉ xem tỷ lệ pass tổng | Bỏ sót kiểm tra quan trọng bị chặn hoặc chưa chạy | Báo cáo theo yêu cầu, rủi ro và trạng thái từng kiểm tra |
| Sửa defect nhưng không cập nhật test | Lỗi có thể quay lại mà không bị phát hiện | Bổ sung kiểm tra hồi quy ổn định và liên kết với defect gốc |
| Cách ly test mà không có owner hoặc thời hạn | Khoảng trống chất lượng tồn tại lâu dài | Gắn người phụ trách, lý do, defect và ngày xem xét |

## 10. Nguyên tắc vận hành cần ghi nhớ

- Dùng cùng mục tiêu chất lượng, mã định danh và tiêu chí kết luận cho kiểm thử thủ công lẫn tự động.
- Chuẩn bị môi trường, cấu hình và dữ liệu có thể tái lập trước khi chạy.
- Đưa kiểm tra tự động nhanh vào CI/CD để phát hiện sớm; dành thời gian thủ công cho khám phá và đánh giá cần phán đoán.
- Thu thập bằng chứng có ngữ cảnh, bảo vệ dữ liệu nhạy cảm và giữ liên kết truy vết.
- Phân loại thất bại trước khi tạo defect; retest bản sửa và chạy hồi quy theo rủi ro.
- Xử lý flaky test tại nguyên nhân gốc; không để retry hoặc cách ly làm sai lệch trạng thái chất lượng.
- Xem test suite là tài sản cần được xem xét, đo lường và bảo trì liên tục.

Khi được tổ chức trong cùng một chu trình, kiểm thử thủ công cung cấp chiều sâu khám phá và góc nhìn của người dùng, còn kiểm thử tự động cung cấp tốc độ và khả năng lặp lại. Giá trị của sự phối hợp nằm ở bằng chứng nhất quán, khả năng tái hiện và quyết định chất lượng có thể giải thích được.
