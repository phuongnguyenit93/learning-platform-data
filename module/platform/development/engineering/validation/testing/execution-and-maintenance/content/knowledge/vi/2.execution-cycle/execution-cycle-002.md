# Tiêu chí bắt đầu, tạm dừng, tiếp tục và kết thúc đợt kiểm thử

Một đợt kiểm thử chỉ tạo ra kết luận đáng tin cậy khi nhóm biết rõ lúc nào có đủ điều kiện để bắt đầu, khi nào cần dừng để bảo vệ tính hợp lệ của kết quả, điều gì phải được khôi phục trước khi tiếp tục và bằng chứng nào cho phép tuyên bố đã hoàn tất. Những quyết định này cần dựa trên tiêu chí đã thống nhất, trạng thái thực tế của môi trường và dữ liệu, cùng bằng chứng có thể truy vết.

Trong bài này, **đợt kiểm thử** (test cycle) là khoảng công việc có phạm vi, mục tiêu, phiên bản phần mềm, cấu hình, môi trường, dữ liệu, nguồn lực và tiêu chí đầu ra được xác định. Một đợt có thể bao gồm nhiều lần chạy (test run), nhiều nhóm kiểm thử và các vòng kiểm thử lại sau khi sửa lỗi. Vì vậy, một lần chạy kết thúc chưa chắc có nghĩa đợt kiểm thử đã kết thúc.

## 1. Bốn quyết định điều khiển vòng đời

Nhóm kiểm thử cần đưa ra bốn quyết định riêng biệt:

| Quyết định | Câu hỏi cần trả lời | Kết quả cần ghi nhận |
|---|---|---|
| Bắt đầu (start) | Các điều kiện tối thiểu để kiểm thử có giá trị đã sẵn sàng chưa? | Go hoặc No-go, phạm vi được phép chạy và người chấp thuận |
| Tạm dừng (pause) | Có sự cố nào làm cho việc tiếp tục tạo thêm rủi ro hoặc kết quả không đáng tin cậy không? | Phần việc bị dừng, lý do, thời điểm, trạng thái và điều kiện khôi phục |
| Tiếp tục (resume) | Nguyên nhân tạm dừng đã được xử lý và trạng thái kiểm thử có thể tái lập chưa? | Phạm vi tiếp tục, các bước xác minh lại và người chấp thuận |
| Kết thúc (end) | Mục tiêu và tiêu chí kết thúc đã đạt, hoặc rủi ro còn lại đã được quyết định rõ ràng chưa? | Kết luận, ngoại lệ, rủi ro tồn dư, bằng chứng và người phê duyệt |

Các quyết định này không nên được suy ra chỉ từ cảm giác “đã sẵn sàng”, số lượng test case đã chạy hoặc một tỷ lệ pass đơn lẻ. Chúng phải tham chiếu đến kế hoạch kiểm thử, tiêu chí chấp nhận, ngưỡng rủi ro và bằng chứng của chính đợt kiểm thử.

## 2. Thiết lập tiêu chí trước khi chạy

Tiêu chí bắt đầu và kết thúc cần được thống nhất trong kế hoạch kiểm thử hoặc tài liệu điều phối đợt kiểm thử trước khi thực thi. Nếu đợi đến khi có kết quả mới đặt ngưỡng, nhóm có thể vô tình thay đổi chuẩn đánh giá để hợp thức hóa một kết quả chưa đạt.

Mỗi tiêu chí nên có bốn thuộc tính:

- **Điều kiện đo được:** mô tả trạng thái cần có, tránh các từ mơ hồ như “ổn định” nếu không nói rõ cách xác minh.
- **Nguồn bằng chứng:** ví dụ phiên bản build, kết quả smoke test, trạng thái dịch vụ, báo cáo dữ liệu hoặc ma trận truy vết.
- **Người quyết định:** người có trách nhiệm xác nhận điều kiện hoặc chấp thuận ngoại lệ.
- **Phạm vi ảnh hưởng:** tiêu chí áp dụng cho toàn bộ đợt, một môi trường, một nhóm test hay một test run.

Không phải mọi tiêu chí đều có mức độ bắt buộc như nhau. Nhóm có thể phân loại:

- **Điều kiện chặn (hard gate):** không đạt thì không được bắt đầu, tiếp tục hoặc tuyên bố hoàn tất. Ví dụ: build không xác định được, môi trường không an toàn, dữ liệu kiểm thử bị sai lệch nghiêm trọng.
- **Điều kiện có thể chấp thuận ngoại lệ (waivable condition):** có thể tiếp tục khi người có thẩm quyền chấp thuận rủi ro, ghi rõ lý do, phạm vi và thời hạn. Ví dụ: một tích hợp phụ chưa sẵn sàng nhưng đã có phương án kiểm thử thay thế được đánh giá là đủ.
- **Thông tin theo dõi (monitoring item):** không trực tiếp chặn quyết định nhưng phải được quan sát trong suốt đợt kiểm thử, như tải nền, độ trễ hoặc tỷ lệ lỗi của một dịch vụ phụ.

Việc phân loại phải dựa trên mức độ ảnh hưởng đến tính hợp lệ của kết quả, an toàn dữ liệu và rủi ro phát hành. Không được dùng ngoại lệ để bỏ qua yêu cầu pháp lý, bảo mật hoặc kiểm soát an toàn bắt buộc.

## 3. Tiêu chí bắt đầu đợt kiểm thử

Quyết định bắt đầu thường được gọi là **entry gate** hoặc **go/no-go**. Mục tiêu là xác nhận nhóm có thể thực thi đúng phạm vi và diễn giải kết quả một cách có căn cứ.

### 3.1. Phạm vi và cơ sở kiểm thử đã rõ

- Mục tiêu, tính năng, luồng nghiệp vụ, nền tảng và loại kiểm thử nằm trong phạm vi đã được xác nhận.
- Yêu cầu, tiêu chí chấp nhận hoặc tài liệu thiết kế liên quan có phiên bản/baseline rõ ràng.
- Test case, test charter hoặc kịch bản thăm dò đã được rà soát đủ để bắt đầu; các trường hợp quan trọng có liên kết đến yêu cầu hoặc rủi ro tương ứng.
- Những nội dung ngoài phạm vi, giả định, phụ thuộc và giới hạn đã được ghi lại để tránh hiểu nhầm khi báo cáo.

Nếu yêu cầu còn thay đổi liên tục, nhóm cần chốt baseline cho đợt hiện tại hoặc đánh giá tác động của thay đổi trước khi chạy. Kết quả từ các phiên bản yêu cầu khác nhau không nên gộp mà không có dấu vết phân biệt.

### 3.2. Build và cấu hình có thể nhận diện

- Bản build đã được triển khai đúng môi trường và có mã định danh như version, commit hoặc build number.
- Các dịch vụ và thành phần phụ thuộc cần thiết đang ở trạng thái hoạt động.
- Feature flag, biến cấu hình, endpoint, quyền truy cập và cấu hình tích hợp khớp với mục tiêu của đợt.
- Có thể xác định chính xác cấu hình đang chạy khi một lỗi được phát hiện.

Một build “mới nhất” nhưng không có mã định danh không phải là baseline đủ tốt. Khi build hoặc cấu hình thay đổi giữa đợt, nhóm phải ghi nhận thay đổi và đánh giá lại phạm vi cần chạy.

### 3.3. Môi trường và dữ liệu sẵn sàng

- Môi trường kiểm thử được cấp phát, có quyền truy cập phù hợp và đáp ứng yêu cầu về dung lượng, kết nối, dịch vụ và công cụ.
- Smoke test hoặc health check xác nhận các luồng nền tảng hoạt động ở mức tối thiểu.
- Dữ liệu kiểm thử đã được tạo, nạp hoặc làm sạch theo kịch bản; có thể nhận diện dữ liệu đầu vào và trạng thái ban đầu.
- Dữ liệu nhạy cảm được xử lý theo quy định; dữ liệu kiểm thử không gây tác động ngoài phạm vi được phép.
- Có quy trình reset, snapshot hoặc khôi phục dữ liệu khi test case làm thay đổi trạng thái dùng chung.

Đối với kiểm thử phụ thuộc thời gian, hàng đợi, email, thanh toán mô phỏng hoặc dịch vụ bên ngoài, cần kiểm tra cả cơ chế giả lập và các điều kiện phụ thuộc. Một trang chủ tải được không chứng minh toàn bộ môi trường đã sẵn sàng.

### 3.4. Nguồn lực, công cụ và cách thu thập bằng chứng đã sẵn sàng

- Người thực thi biết phạm vi, lịch chạy, cách báo lỗi và đầu mối xử lý khi có blocker.
- Tài khoản, vai trò, chứng thư, secret và quyền truy cập cần thiết đã được cấp theo nguyên tắc tối thiểu.
- Công cụ chạy test, quản lý test case, quản lý defect, log, trace, metric và nơi lưu artifact hoạt động.
- Quy ước đặt tên, thời điểm, múi giờ và liên kết giữa test run, test case, build, môi trường, dữ liệu và defect đã rõ.
- Nhóm biết cách phân loại lỗi sản phẩm, lỗi môi trường, lỗi dữ liệu và lỗi của chính test.

### 3.5. Đánh giá rủi ro và quyết định Go/No-go

Trước khi bắt đầu, người điều phối tổng hợp các điều kiện trên và ghi quyết định. Nếu một hard gate chưa đạt, kết quả là **No-go** cho phạm vi bị ảnh hưởng. Nhóm có thể tiếp tục chuẩn bị hoặc chạy một phạm vi độc lập đã được xác nhận, nhưng phải ghi rõ phần nào chưa được phép chạy.

Ví dụ về bản ghi quyết định:

| Hạng mục | Bằng chứng | Kết quả |
|---|---|---|
| Build | `build-2026.12.11.3`, commit `a1b2c3d` | Đạt |
| Môi trường | Health check của API và cơ sở dữ liệu | Đạt |
| Dữ liệu | Bộ dữ liệu `checkout-cycle-04`, đã reset | Đạt |
| Phạm vi | 42 test case đã liên kết với yêu cầu | Đạt |
| Tích hợp vận chuyển | Sandbox đang gián đoạn | Không đạt; chặn nhóm test tích hợp vận chuyển |
| Quyết định | Chỉ chạy nhóm thanh toán mô phỏng và đơn hàng nội bộ | Go có giới hạn |

Đây là ví dụ minh họa cách giới hạn phạm vi; các ngưỡng và quyết định thực tế phải theo kế hoạch và mức rủi ro của sản phẩm.

## 4. Tiêu chí tạm dừng đợt kiểm thử

Tạm dừng là quyết định kiểm soát chất lượng khi việc chạy tiếp có thể tạo ra dữ liệu sai, tiêu tốn nguồn lực vô ích, che khuất nguyên nhân lỗi hoặc gây tác động ngoài dự kiến. Tạm dừng không đồng nghĩa với thất bại của sản phẩm hay hủy bỏ đợt kiểm thử.

### 4.1. Các tình huống thường cần tạm dừng

| Tình huống | Vì sao cần dừng | Phạm vi xem xét |
|---|---|---|
| Build sai, thiếu thành phần hoặc thay đổi ngoài kế hoạch | Kết quả không còn đại diện cho baseline đã thống nhất | Các test phụ thuộc build/thành phần đó |
| Môi trường mất ổn định hoặc dịch vụ thiết yếu không hoạt động | Không phân biệt được lỗi sản phẩm với lỗi môi trường | Nhóm test phụ thuộc môi trường; có thể là toàn đợt |
| Dữ liệu sai, bị nhiễm bẩn hoặc không thể reset | Kết quả có thể không tái lập và làm sai trạng thái dùng chung | Các test dùng chung dữ liệu hoặc tài nguyên liên quan |
| Phát hiện lỗi nghiêm trọng có nguy cơ mất dữ liệu, lộ dữ liệu hoặc tác động hệ thống khác | Tiếp tục có thể làm tăng thiệt hại | Dừng ngay phạm vi liên quan và kích hoạt quy trình xử lý sự cố phù hợp |
| Tích hợp hoặc dịch vụ bên ngoài bị gián đoạn | Các kết quả phụ thuộc không còn hợp lệ | Các test tích hợp liên quan |
| Test suite tạo ra lỗi hàng loạt hoặc dấu hiệu flaky bất thường | Tín hiệu kiểm thử không đủ tin cậy để đánh giá sản phẩm | Suite, nhóm test hoặc pipeline bị ảnh hưởng |
| Thay đổi yêu cầu hoặc tiêu chí chấp nhận làm mất hiệu lực kịch bản | Test case có thể đang kiểm tra hành vi đã lỗi thời | Các test bị ảnh hưởng bởi thay đổi |
| Thiếu người có quyền thao tác hoặc giám sát an toàn | Không thể xử lý tình huống phát sinh đúng cách | Phạm vi cần vai trò đó |

Không phải mọi test case thất bại đều buộc dừng toàn bộ đợt. Nếu một test độc lập thất bại và môi trường vẫn hợp lệ, nhóm có thể ghi defect rồi tiếp tục phần còn lại. Quyết định tạm dừng cần tương xứng với phạm vi ảnh hưởng và rủi ro.

### 4.2. Phân biệt tạm dừng toàn bộ và tạm dừng có giới hạn

- **Tạm dừng toàn bộ:** áp dụng khi baseline, môi trường dùng chung, dữ liệu nền hoặc điều kiện an toàn của toàn đợt không còn đáng tin cậy.
- **Tạm dừng một phần:** áp dụng khi vấn đề chỉ ảnh hưởng đến một nền tảng, tích hợp, nhóm test, bộ dữ liệu hoặc test run cụ thể. Những phần độc lập có thể tiếp tục nếu điều đó không làm sai lệch kết quả và đã được người điều phối xác nhận.
- **Chặn một test case:** áp dụng khi chỉ một test case không thể thực thi do thiếu điều kiện riêng. Cần ghi trạng thái Blocked và lý do, không tính test đó như Pass.

### 4.3. Cách thực hiện việc tạm dừng

Khi quyết định tạm dừng, người thực thi và điều phối nên:

1. Dừng khởi chạy các test mới trong phạm vi bị ảnh hưởng; xử lý an toàn những test đang chạy dở.
2. Ghi thời điểm, người quyết định, lý do, phạm vi, mức độ ảnh hưởng và điều kiện để xem xét tiếp tục.
3. Lưu trạng thái hiện tại: build, commit, cấu hình, môi trường, dữ liệu, test run, test case đã chạy, kết quả, log, trace, ảnh chụp và artifact liên quan.
4. Tạo hoặc liên kết defect/incident nếu vấn đề thuộc sản phẩm, môi trường hoặc dữ liệu; ghi rõ mức độ nghiêm trọng, mức ưu tiên và người phụ trách.
5. Bảo vệ dữ liệu và tài nguyên: kết thúc giao dịch mô phỏng, dừng job có thể gây tác động, khóa dữ liệu dùng chung hoặc khôi phục snapshot khi cần.
6. Thông báo trạng thái cho các bên liên quan, nêu rõ phần nào dừng, phần nào vẫn được phép tiếp tục và thời điểm đánh giá lại.

Không xóa log, kết quả thất bại hoặc dữ liệu trung gian chỉ để làm sạch báo cáo. Nếu cần làm sạch môi trường, hãy lưu bằng chứng trước và ghi lại thao tác reset.

## 5. Tiêu chí tiếp tục sau khi tạm dừng

Quyết định tiếp tục (resume) xác nhận rằng nguyên nhân gây dừng đã được xử lý đủ để các kết quả mới có ý nghĩa. Việc một ticket chuyển sang trạng thái Fixed hoặc một dịch vụ trả về HTTP 200 chưa tự động chứng minh đợt kiểm thử có thể tiếp tục.

### 5.1. Xác minh nguyên nhân đã được xử lý

- Nguyên nhân tạm dừng đã được xác định hoặc đã có biện pháp giảm thiểu được đánh giá và chấp thuận.
- Bản sửa đã được triển khai đúng môi trường; build, commit và cấu hình mới được ghi nhận.
- Môi trường, dịch vụ phụ thuộc, quyền truy cập và công cụ thu thập bằng chứng hoạt động trở lại.
- Dữ liệu được khôi phục, tạo mới hoặc reset về trạng thái đã định nghĩa; các dữ liệu bị ảnh hưởng đã được cô lập.
- Các thay đổi trong thời gian tạm dừng được rà soát để xác định tác động đến test case và phạm vi.

### 5.2. Chạy xác minh trước khi mở lại phạm vi

Trước khi tiếp tục, nhóm nên chạy một tập kiểm tra nhỏ có mục tiêu:

- Health check và smoke test để xác nhận môi trường hoạt động.
- Kiểm tra cấu hình, feature flag, endpoint, quyền và phiên bản dịch vụ.
- Kiểm tra dữ liệu đầu vào và trạng thái ban đầu của các luồng bị ảnh hưởng.
- Chạy lại test case đã thất bại hoặc bị gián đoạn để xác minh bản sửa; giữ liên kết với defect gốc.
- Chạy regression có chọn lọc đối với các luồng có nguy cơ bị ảnh hưởng bởi thay đổi.

Phạm vi xác minh phải dựa trên phân tích tác động. Một bản sửa ở thành phần dùng chung có thể yêu cầu regression rộng hơn một bản sửa chỉ ảnh hưởng đến một nhãn giao diện.

### 5.3. Khôi phục khả năng tái lập

Trước khi resume, cần xác nhận nhóm có thể trả lời các câu hỏi: test đang tiếp tục trên build nào; cấu hình nào đã thay đổi; dữ liệu nào được dùng; test case nào đã chạy trước khi dừng; test nào cần chạy lại; và kết quả cũ nào vẫn còn giá trị. Nếu không thể phân biệt kết quả trước và sau thay đổi, cần tạo test run mới hoặc baseline mới để tránh trộn các kết quả không tương đương.

Người điều phối ghi quyết định tiếp tục, phạm vi được mở lại, bằng chứng xác minh, rủi ro còn lại và người chấp thuận. Nếu một hard gate vẫn chưa đạt, phạm vi tương ứng tiếp tục ở trạng thái tạm dừng.

## 6. Tiêu chí kết thúc đợt kiểm thử

Tiêu chí kết thúc (exit criteria) xác định khi nào nhóm có đủ bằng chứng để đưa ra kết luận về chất lượng trong phạm vi đã cam kết. Một đợt có thể kết thúc theo hai trạng thái khác nhau:

- **Hoàn tất theo tiêu chí:** các mục tiêu và ngưỡng bắt buộc đã đạt.
- **Đóng có ngoại lệ:** đợt được đóng theo quyết định quản trị dù còn tiêu chí chưa đạt; ngoại lệ, rủi ro tồn dư, người chấp thuận và hành động tiếp theo phải được ghi rõ. Trạng thái này không được báo cáo như thể mọi tiêu chí đã đạt.

### 6.1. Phạm vi và mức bao phủ

- Các nhóm test trong phạm vi đã được thực thi hoặc có lý do được phê duyệt cho phần không thực thi.
- Mức bao phủ yêu cầu, rủi ro, nền tảng, trình duyệt, cấu hình hoặc luồng nghiệp vụ đạt ngưỡng đã thống nhất.
- Mọi test case có trạng thái cuối rõ ràng: Pass, Fail, Blocked, Not Run hoặc trạng thái tương đương của công cụ.
- Test case bị bỏ qua, bị chặn hoặc bị loại khỏi phạm vi có lý do và người chấp thuận.

Không nên dùng số lượng test case đã chạy làm đại diện duy nhất cho độ bao phủ. Một trăm test case ít rủi ro có thể không bù được một luồng thanh toán quan trọng chưa được kiểm thử.

### 6.2. Kết quả và defect

- Các test case quan trọng đã có kết quả và bằng chứng tương ứng.
- Defect được phân loại, liên kết với test run/build/môi trường, có mức độ nghiêm trọng, mức ưu tiên, người phụ trách và trạng thái hiện tại.
- Các lỗi chặn hoặc lỗi nghiêm trọng đáp ứng ngưỡng xử lý đã thống nhất; lỗi còn mở có đánh giá tác động và quyết định chấp thuận rủi ro.
- Các bản sửa đã được retest; regression cần thiết đã chạy và có kết quả.
- Các lỗi flaky đã được phân tích, ghi nhận và xử lý theo chính sách; không được xem một lần retry thành công là bằng chứng đủ để bỏ qua lần thất bại ban đầu.

**Severity** mô tả mức độ tác động của lỗi; **priority** mô tả thứ tự cần xử lý. Một lỗi có severity cao thường cần ưu tiên cao, nhưng hai khái niệm không thay thế nhau. Việc đóng đợt cần xem cả mức độ tác động lẫn quyết định kinh doanh/rủi ro đã được phê duyệt.

### 6.3. Bằng chứng và khả năng truy vết

Báo cáo cuối cần cho phép người khác lần theo đường dẫn từ yêu cầu đến kết quả:

`Yêu cầu/rủi ro → test case → test run → build/cấu hình/môi trường/dữ liệu → kết quả và artifact → defect (nếu có) → retest/regression → kết luận`

Bằng chứng nên bao gồm khi phù hợp:

- Phiên bản yêu cầu và phạm vi được kiểm thử.
- Build, commit, cấu hình, feature flag và thông tin môi trường.
- Phiên bản test suite, dữ liệu hoặc seed dùng để chạy.
- Kết quả theo test case, log, trace, ảnh chụp, báo cáo tự động và artifact của CI.
- Danh sách defect, liên kết bản sửa, kết quả retest và regression.
- Các lần tạm dừng/tiếp tục, thay đổi phạm vi, ngoại lệ và quyết định chấp thuận.

Artifact phải được lưu ở nơi có quyền truy cập phù hợp, có quy ước tên và thời hạn lưu theo chính sách của nhóm. Không đưa secret, token hoặc dữ liệu cá nhân không cần thiết vào log hay báo cáo.

### 6.4. Kết luận và bàn giao

Báo cáo kết thúc nên nêu rõ:

1. Mục tiêu, phạm vi, thời gian và baseline của đợt.
2. Tổng số test theo từng trạng thái và mức bao phủ theo yêu cầu/rủi ro.
3. Kết quả theo nhóm chức năng hoặc nền tảng; các xu hướng lỗi đáng chú ý.
4. Defect còn mở, tác động, mức độ rủi ro và quyết định xử lý.
5. Các test bị chặn, không chạy, flaky hoặc có giới hạn về môi trường/dữ liệu.
6. Các lần thay đổi build/cấu hình và những phần đã chạy lại.
7. Kết luận trong đúng phạm vi đã kiểm thử, khuyến nghị và người chấp thuận.

Sau khi đóng, nhóm lưu trữ artifact, cập nhật trạng thái test cycle, bàn giao defect còn mở và ghi lại bài học vận hành. Nếu cần kiểm thử bổ sung sau một thay đổi mới, hãy mở test cycle hoặc test run mới có liên kết với đợt trước thay vì sửa ngược lịch sử kết quả.

## 7. Đọc đúng các chỉ số khi quyết định kết thúc

Các chỉ số giúp nhóm nhìn thấy xu hướng và khoảng trống, nhưng cần được diễn giải cùng phạm vi và rủi ro.

| Chỉ số | Cách hiểu | Giới hạn cần lưu ý |
|---|---|---|
| Execution coverage | Tỷ lệ test case đã có kết quả trên tổng số test case dự kiến | Không phản ánh mức quan trọng của từng test case |
| Requirement/risk coverage | Tỷ lệ yêu cầu hoặc rủi ro có test liên kết và bằng chứng thực thi | Liên kết tồn tại chưa chứng minh test có chất lượng |
| Pass rate | Tỷ lệ Pass trên tập test được tính theo quy ước đã công bố | Cần công bố cách xử lý Blocked, Not Run và retry; không nên che số Fail ban đầu |
| Defect distribution | Số defect theo severity, priority, trạng thái và khu vực | Số lượng thấp có thể do thiếu kiểm thử hoặc thiếu khả năng phát hiện |
| Blocked rate | Tỷ lệ test không thể thực thi do phụ thuộc hoặc điều kiện chưa sẵn sàng | Tỷ lệ cao thường cho thấy vấn đề về môi trường, dữ liệu hoặc phối hợp |
| Flaky rate | Tỷ lệ test có kết quả không ổn định khi chạy trong điều kiện tương đương | Cần xác định cửa sổ đo và phân biệt nguyên nhân môi trường với lỗi test/sản phẩm |

Ví dụ, pass rate cao nhưng các test rủi ro cao đều Blocked không phải là cơ sở đủ để kết luận chất lượng tốt. Ngược lại, một số test ít quan trọng thất bại đã được xác định nguyên nhân và chấp thuận có thể không chặn việc đóng đợt, nếu tiêu chí đã cho phép và rủi ro được ghi rõ.

## 8. Xử lý flaky test trong quyết định vòng đời

Flaky test là test có kết quả thay đổi giữa các lần chạy trong điều kiện được cho là tương đương, mà không có thay đổi sản phẩm giải thích được. Nguyên nhân có thể nằm ở đồng bộ bất ổn, dữ liệu dùng chung, phụ thuộc thời gian, thứ tự chạy, tài nguyên môi trường hoặc chính lỗi sản phẩm có tính gián đoạn.

Khi phát hiện flaky test:

1. Giữ lại kết quả thất bại đầu tiên cùng log, trace, timestamp, build và dữ liệu liên quan.
2. Chạy lại theo chính sách đã định nghĩa để thu thập thêm bằng chứng; ghi từng lần chạy và không ghi đè kết quả cũ.
3. Phân tích nguyên nhân theo nhóm: sản phẩm, test code, dữ liệu, môi trường hoặc phụ thuộc bên ngoài.
4. Nếu cần quarantine test, ghi lý do, người sở hữu, phạm vi ảnh hưởng, ticket sửa và thời hạn xem xét lại.
5. Chỉ đưa test trở lại suite chính sau khi có bằng chứng về tính ổn định và kết quả xác minh phù hợp.

Retry có thể giúp phân biệt lỗi nhất thời, nhưng không làm cho test trở nên đáng tin cậy. Pipeline không nên chuyển trạng thái xanh chỉ vì một lần chạy lại thành công nếu lần thất bại ban đầu bị loại khỏi báo cáo. Nếu flaky test ảnh hưởng đến luồng quan trọng hoặc làm mất khả năng đánh giá chất lượng, nhóm cần tạm dừng phạm vi liên quan hoặc đóng đợt với giới hạn được công bố rõ ràng.

## 9. Ví dụ xuyên suốt: kiểm thử luồng đặt hàng

Một nhóm chuẩn bị kiểm thử luồng đặt hàng gồm tạo giỏ hàng, áp mã giảm giá, thanh toán mô phỏng và xác nhận đơn. Nhóm đã thống nhất 30 test case, trong đó có 8 test case rủi ro cao liên quan đến tính đúng đắn của giá và trạng thái đơn.

**Trước khi bắt đầu:** build được định danh, API và cơ sở dữ liệu qua health check, bộ dữ liệu có thể reset, tài khoản người mua và người vận hành hoạt động, test case liên kết với yêu cầu. Sandbox vận chuyển đang gián đoạn nên nhóm không chạy nhóm tích hợp vận chuyển; người điều phối ghi phạm vi Go có giới hạn và lý do.

**Trong khi thực thi:** một test phát hiện đơn hàng bị tạo hai lần khi callback thanh toán được gửi lặp. Vì đây là rủi ro dữ liệu và nghiệp vụ nghiêm trọng, nhóm dừng các test có thể tạo giao dịch tương tự, lưu request/response, log, trace, dữ liệu đơn và build, rồi tạo defect liên kết với test run. Các test đọc danh mục sản phẩm độc lập vẫn có thể tiếp tục nếu người điều phối xác nhận chúng không dùng chung dữ liệu bị ảnh hưởng.

**Trước khi tiếp tục:** nhóm xác minh bản sửa đã được triển khai, kiểm tra cơ chế idempotency, reset dữ liệu, chạy smoke test và retest kịch bản callback lặp. Sau đó nhóm chạy regression cho tạo đơn, cập nhật trạng thái thanh toán và truy vấn đơn hàng. Test run mới được tạo để phân biệt kết quả trước và sau bản sửa.

**Khi kết thúc:** nhóm đối chiếu 30 test case với trạng thái cuối, xác nhận đủ bằng chứng cho 8 test rủi ro cao, ghi rõ nhóm vận chuyển chưa được kiểm thử do sandbox gián đoạn, tổng hợp defect còn mở và xin quyết định chấp thuận rủi ro nếu cần. Báo cáo kết luận rằng luồng đặt hàng trong phạm vi đã chạy đạt hay chưa đạt tiêu chí; báo cáo không suy rộng kết luận sang tích hợp vận chuyển chưa được kiểm thử.

Ví dụ này cho thấy phạm vi, build, dữ liệu, kết quả và quyết định phải được nối với nhau. Khi một điều kiện thay đổi, nhóm cần xác định phần kết quả nào còn giá trị và phần nào phải chạy lại.

## 10. Mẫu ghi nhận quyết định

Có thể dùng mẫu ngắn sau cho mỗi lần bắt đầu, tạm dừng, tiếp tục hoặc kết thúc. Nhóm nên điều chỉnh các trường theo công cụ quản lý hiện có, nhưng phải giữ được lịch sử quyết định và bằng chứng.

```yaml
test_cycle: "checkout-regression-2026-12"
decision: "START | PAUSE | RESUME | END"
timestamp: "2026-12-11T09:00:00+07:00"
owner: "test-lead"
scope: "checkout-api, order-state"
baseline:
  build: "build-2026.12.11.3"
  commit: "a1b2c3d"
  environment: "staging-02"
  configuration: "checkout-staging-v4"
  test_suite: "checkout-suite-12"
  test_data: "checkout-cycle-04"
criteria:
  - name: "API health check"
    result: "PASS"
    evidence: "artifact://health-check-001"
  - name: "Critical defect gate"
    result: "PASS"
    evidence: "defect-query://cycle-2026-12"
decision_result: "GO | NO_GO | PAUSED | RESUMED | COMPLETED | CLOSED_WITH_EXCEPTION"
affected_scope: []
reason: ""
risks_and_exceptions: []
required_actions: []
approver: ""
related_test_runs: []
related_defects: []
evidence_index: ""
```

Các giá trị trong mẫu chỉ minh họa cấu trúc. Thời điểm, mã build, người phụ trách, ngưỡng và liên kết bằng chứng phải lấy từ hệ thống thực tế của đợt kiểm thử.

## 11. Danh sách kiểm tra nhanh

**Trước khi bắt đầu**

- [ ] Phạm vi, baseline yêu cầu và tiêu chí chấp nhận đã rõ.
- [ ] Build, commit và cấu hình có thể nhận diện.
- [ ] Môi trường, dịch vụ phụ thuộc và công cụ đã qua kiểm tra cần thiết.
- [ ] Dữ liệu có thể tái tạo/reset và tuân thủ quy định.
- [ ] Test case, người thực thi, quyền truy cập và nơi lưu bằng chứng đã sẵn sàng.
- [ ] Rủi ro, hard gate, ngoại lệ và người chấp thuận đã được ghi nhận.

**Khi tạm dừng**

- [ ] Phạm vi dừng và lý do được mô tả rõ.
- [ ] Trạng thái build, cấu hình, môi trường, dữ liệu và test run đã được lưu.
- [ ] Log, trace, artifact và kết quả thất bại được bảo toàn.
- [ ] Defect/incident và người phụ trách đã được liên kết.
- [ ] Điều kiện resume và người có quyền quyết định đã rõ.

**Trước khi tiếp tục**

- [ ] Nguyên nhân tạm dừng đã được xử lý hoặc có biện pháp giảm thiểu được chấp thuận.
- [ ] Build, cấu hình, môi trường, dữ liệu và quyền truy cập đã được xác minh lại.
- [ ] Smoke test, retest và regression theo phân tích tác động đã có kết quả.
- [ ] Test run và baseline mới được ghi nhận khi cần để giữ khả năng truy vết.

**Trước khi kết thúc**

- [ ] Phạm vi và mức bao phủ được đối chiếu với kế hoạch.
- [ ] Mọi test có trạng thái cuối; test bị chặn/không chạy có lý do.
- [ ] Defect, retest, regression và flaky test được tổng hợp trung thực.
- [ ] Bằng chứng đủ để truy vết từ yêu cầu đến kết quả.
- [ ] Rủi ro tồn dư, ngoại lệ, kết luận và người chấp thuận được ghi nhận.
- [ ] Artifact được lưu trữ và công việc còn mở được bàn giao.

## 12. Nguyên tắc vận hành cần duy trì

- **Quyết định dựa trên bằng chứng:** mỗi lần đổi trạng thái phải có lý do, người chịu trách nhiệm và dữ liệu hỗ trợ.
- **Giữ lịch sử:** không ghi đè kết quả cũ khi chạy lại, thay build hoặc sửa dữ liệu; tạo liên kết đến lần chạy mới.
- **Tách phạm vi hợp lý:** dừng đúng phần bị ảnh hưởng khi có thể chứng minh các phần còn lại độc lập và an toàn.
- **Công bố giới hạn:** báo cáo chỉ kết luận trong phạm vi thực sự được kiểm thử; ngoại lệ và test chưa chạy phải hiển thị.
- **Tái lập được:** người khác có thể xác định build, cấu hình, môi trường, dữ liệu và phiên bản suite đã tạo ra kết quả.
- **Không che flaky test:** retry, quarantine và việc đưa test trở lại suite phải có chính sách, chủ sở hữu và bằng chứng.

Khi duy trì được các nguyên tắc này, nhóm có thể điều phối đợt kiểm thử nhất quán qua nhiều người, nhiều môi trường và nhiều lần chạy; đồng thời giữ được cơ sở đáng tin cậy để phân tích thất bại, quản lý defect và quyết định chất lượng trước khi phát hành.
