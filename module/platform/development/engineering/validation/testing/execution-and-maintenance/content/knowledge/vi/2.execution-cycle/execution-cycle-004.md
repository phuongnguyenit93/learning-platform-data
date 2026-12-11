# Phân công thực thi, người tiếp nhận lỗi và người xử lý môi trường

## Mục tiêu và nguyên tắc phân công

Một đợt kiểm thử chỉ vận hành ổn định khi mỗi công việc có người chịu trách nhiệm rõ ràng: chuẩn bị và điều phối lượt chạy, thực hiện test case, tiếp nhận và phân loại lỗi, xử lý sự cố môi trường, rồi xác nhận kết quả sau khắc phục. Phân công cần giúp cả nhóm trả lời được ba câu hỏi tại mọi thời điểm:

- Ai đang thực hiện kiểm thử và chịu trách nhiệm về bằng chứng của lượt chạy?
- Ai tiếp nhận báo cáo, xác minh thông tin và quyết định chuyển lỗi đến nhóm nào?
- Ai có quyền và đủ năng lực điều tra, khôi phục hoặc thay đổi môi trường kiểm thử?

Ba trách nhiệm này có thể do ba người khác nhau đảm nhiệm hoặc được kết hợp trong một nhóm nhỏ. Dù tổ chức theo cách nào, mỗi trách nhiệm phải có một người được chỉ định cụ thể và một người thay thế khi cần. Không để một lỗi hoặc một sự cố ở trạng thái chờ mà không có chủ sở hữu, thời điểm cập nhật tiếp theo và điều kiện hoàn tất.

Phân công tốt tuân theo các nguyên tắc sau:

1. **Một đầu mối chịu trách nhiệm cho mỗi việc.** Nhiều người có thể hỗ trợ, nhưng cần xác định ai cập nhật trạng thái và điều phối bước tiếp theo.
2. **Tách kết quả kiểm thử khỏi tình trạng môi trường.** Một test case không chạy được vì dịch vụ kiểm thử ngừng hoạt động không tự động chứng minh sản phẩm có lỗi. Ghi nhận đúng loại sự kiện giúp tránh tạo defect sai và tránh bỏ sót lỗi thật.
3. **Người tiếp nhận lỗi không mặc nhiên là người sửa lỗi.** Người tiếp nhận bảo đảm báo cáo đủ thông tin, được phân loại và chuyển đúng nhóm. Nhóm phát triển hoặc nhóm phụ trách thành phần mới chịu trách nhiệm điều tra và sửa nguyên nhân.
4. **Mọi lần chuyển giao đều có dấu vết.** Ghi người bàn giao, người nhận, thời điểm, trạng thái, bằng chứng và hành động tiếp theo trong hệ thống quản lý kiểm thử hoặc defect.
5. **Không thay đổi môi trường một cách âm thầm.** Mọi thay đổi cấu hình, phiên bản, dữ liệu nền hoặc dịch vụ phụ thuộc đều phải được ghi nhận để kết quả có thể tái lập.

## 1. Các vai trò trong một lượt kiểm thử

### Điều phối viên kiểm thử hoặc Test Lead

Điều phối viên chịu trách nhiệm tổ chức lượt chạy theo phạm vi và kế hoạch đã thống nhất. Công việc thường gồm:

- Chốt phạm vi, build cần kiểm thử, bộ test, môi trường và tiêu chí bắt đầu hoặc kết thúc.
- Chia test case cho người thực thi dựa trên năng lực, quyền truy cập, mức độ phụ thuộc và tải công việc.
- Xác nhận môi trường, dữ liệu và tài khoản cần thiết đã sẵn sàng.
- Theo dõi tiến độ, xử lý xung đột phân công và điều phối khi có blocker.
- Bảo đảm các lỗi và sự cố môi trường có người tiếp nhận.
- Tổng hợp kết quả, rủi ro còn mở và đề xuất tiếp tục, tạm dừng hoặc kết thúc lượt chạy.

Điều phối viên không cần trực tiếp chạy mọi test case. Trách nhiệm chính của vai trò này là giữ cho toàn bộ lượt kiểm thử có trạng thái minh bạch và có thể kiểm soát.

### Người thực thi kiểm thử (Test Executor)

Người thực thi chịu trách nhiệm chạy các test case được giao theo đúng phiên bản, môi trường, dữ liệu và bước kiểm thử đã xác định. Người này cần:

- Kiểm tra điều kiện trước khi chạy, gồm build, cấu hình, dữ liệu và quyền truy cập.
- Thực hiện các bước theo test case; không tự ý bỏ qua bước có thể làm thay đổi ý nghĩa kiểm thử.
- Ghi kết quả thực tế, đối chiếu với kết quả mong đợi và lưu bằng chứng.
- Đánh dấu chính xác trạng thái: đạt, không đạt, bị chặn, chưa chạy hoặc được bỏ qua theo quy tắc của dự án.
- Tạo báo cáo lỗi khi có sai lệch có thể tái hiện; cung cấp thông tin môi trường khi nghi ngờ sự cố.
- Báo ngay cho điều phối viên khi gặp blocker ảnh hưởng đến nhiều test case hoặc có nguy cơ làm sai lệch kết quả.

Người thực thi phải ghi lại những gì đã quan sát được, không suy đoán nguyên nhân kỹ thuật khi chưa có bằng chứng. Ví dụ, nên mô tả “yêu cầu trả về mã 503 và màn hình không tải được” thay vì kết luận ngay “module thanh toán bị lỗi”.

### Người tiếp nhận và phân loại lỗi (Defect Triage Owner)

Đây là đầu mối nhận báo cáo lỗi từ người thực thi và bảo đảm báo cáo đi đúng quy trình. Vai trò này thường do QA Lead, Test Lead hoặc một thành viên được phân công trong nhóm QA đảm nhiệm.

Trách nhiệm chính:

- Xác nhận đã nhận báo cáo và kiểm tra các trường thông tin bắt buộc.
- Đánh giá khả năng tái hiện, kiểm tra lỗi trùng và đối chiếu với phạm vi phiên bản đang kiểm thử.
- Phân biệt lỗi sản phẩm với lỗi dữ liệu, cấu hình, môi trường, test script hoặc thay đổi yêu cầu.
- Gán mức độ nghiêm trọng (severity) và hỗ trợ xác định độ ưu tiên xử lý (priority) theo quy ước dự án.
- Chuyển báo cáo đến nhóm hoặc cá nhân sở hữu thành phần liên quan; ghi rõ người nhận và thời hạn phản hồi.
- Theo dõi trạng thái đến khi có quyết định: xác nhận lỗi, cần bổ sung thông tin, lỗi trùng, không phải lỗi, hoãn xử lý hoặc đã sửa.
- Trả lại cho người thực thi các điều kiện cần kiểm tra lại sau khi bản sửa được triển khai.

Người tiếp nhận có thể hỗ trợ điều tra, nhưng không được để việc phân loại kéo dài khiến báo cáo mất chủ sở hữu. Nếu chưa đủ dữ liệu để kết luận, hãy đặt trạng thái chờ bổ sung và chỉ rõ ai cần cung cấp thông tin gì.

### Người phụ trách môi trường (Environment Owner)

Người phụ trách môi trường chịu trách nhiệm về tính sẵn sàng và cấu hình của môi trường kiểm thử trong phạm vi được giao. Phạm vi có thể gồm máy chủ, container, dịch vụ phụ thuộc, mạng, chứng thư, cấu hình, tài khoản kỹ thuật, phiên bản triển khai và công cụ quan sát.

Trách nhiệm chính:

- Duy trì cấu hình môi trường theo baseline đã được phê duyệt.
- Kiểm tra tình trạng dịch vụ, tài nguyên, kết nối và các phụ thuộc trước hoặc trong lượt chạy.
- Tiếp nhận sự cố môi trường, xác định phạm vi ảnh hưởng và thông báo thời gian dự kiến cập nhật.
- Điều tra log, metric, trace, trạng thái triển khai và thay đổi cấu hình.
- Khôi phục hoặc điều chỉnh môi trường theo quy trình kiểm soát thay đổi.
- Ghi lại thay đổi, thời điểm, người thực hiện, kết quả xác minh và tác động đến lượt kiểm thử.
- Thông báo khi môi trường đã ổn định để QA đánh giá và chạy lại các test case bị ảnh hưởng.

Người phụ trách môi trường chịu trách nhiệm khôi phục môi trường; người thực thi kiểm thử vẫn chịu trách nhiệm xác nhận lại hành vi của ứng dụng sau khi môi trường được khôi phục. Nếu nguyên nhân thuộc dữ liệu kiểm thử hoặc quyền truy cập nghiệp vụ, cần chuyển đúng chủ sở hữu dữ liệu hoặc hệ thống định danh thay vì mặc định giao cho Environment Owner.

### Người sửa lỗi sản phẩm (Developer hoặc Component Owner)

Người sửa lỗi chịu trách nhiệm phân tích nguyên nhân trong mã nguồn hoặc thành phần sản phẩm, tạo bản sửa và cung cấp thông tin về phạm vi ảnh hưởng. Sau khi bản sửa được triển khai, người này bàn giao phiên bản, thay đổi liên quan và lưu ý cần kiểm thử lại cho QA. Người sửa lỗi không tự đánh dấu test case là đạt thay cho người thực thi hoặc người có trách nhiệm xác nhận.

## 2. Ma trận trách nhiệm tham khảo

Bảng dưới đây dùng ký hiệu RACI: **R** là người trực tiếp thực hiện; **A** là người chịu trách nhiệm cuối cùng và bảo đảm công việc hoàn tất; **C** là người được tham vấn; **I** là người cần được thông báo. Mỗi hoạt động nên có đúng một vai trò A. Có thể điều chỉnh ma trận theo quy mô nhóm, miễn là không để trống trách nhiệm.

| Hoạt động | Test Lead | Test Executor | Defect Triage Owner | Environment Owner | Developer |
|---|---|---|---|---|---|
| Chốt phạm vi và phân công lượt chạy | A/R | I | C | C | I |
| Xác nhận điều kiện sẵn sàng | A | R | I | R | I |
| Thực thi test case và lưu bằng chứng | A | R | I | C | I |
| Tạo báo cáo lỗi | I | R | A | C | I |
| Tiếp nhận, phân loại và chuyển lỗi | C | C | A/R | C | C |
| Điều tra và sửa lỗi sản phẩm | I | C | C | I | A/R |
| Điều tra và khôi phục môi trường | A | C | I | R | C |
| Kiểm thử lại sau khi sửa | A | R | C | C | I |
| Tổng hợp và đóng lượt kiểm thử | A/R | C | C | C | I |

Nếu một người kiêm nhiều vai trò, cần ghi rõ vai trò họ đang đảm nhiệm trong từng sự kiện. Ví dụ, một QA Lead có thể vừa điều phối lượt chạy vừa tiếp nhận defect, nhưng vẫn cần phân biệt hai bước trong lịch sử xử lý.

## 3. Phân công trước khi bắt đầu lượt chạy

Trước khi giao việc, điều phối viên cần thống nhất các thông tin tối thiểu:

- **Định danh lượt chạy:** mã run, mục tiêu, phạm vi, bộ test và tiêu chí hoàn tất.
- **Phiên bản:** build hoặc commit, nhánh phát hành và thời điểm triển khai.
- **Môi trường:** tên môi trường, cấu hình hoặc baseline, dịch vụ phụ thuộc và dữ liệu cần dùng.
- **Người thực thi:** test case được giao, thời hạn, quyền truy cập và người hỗ trợ.
- **Đầu mối xử lý:** người tiếp nhận defect, người phụ trách môi trường và kênh báo blocker.
- **Bằng chứng:** nơi lưu log, ảnh chụp, video, request/response đã che dữ liệu nhạy cảm và kết quả tự động.
- **Quy tắc dừng:** điều kiện tạm dừng toàn bộ lượt chạy hoặc chỉ tạm dừng một nhóm test bị ảnh hưởng.

Nên ghi phân công ở nơi cả nhóm có thể truy cập, chẳng hạn hệ thống quản lý test hoặc bảng theo dõi lượt chạy. Một dòng phân công hữu ích có thể có dạng:

| Run | Test case | Executor | Môi trường | Người nhận defect | Environment Owner | Trạng thái |
|---|---|---|---|---|---|---|
| RUN-2026-041 | TC-LOGIN-01 đến 05 | Nguyễn A | QA-02 | QA Lead B | Ops C | Assigned |

Ví dụ trên chỉ minh họa cấu trúc; tên người, mã run và môi trường phải lấy từ dự án thực tế. Khi đổi người thực thi, cần cập nhật người nhận và thời điểm bàn giao để tránh hai người cùng chạy hoặc bỏ sót test case.

Không phân công chỉ dựa trên số lượng test case. Cần cân nhắc mức độ phức tạp, kỹ năng chuyên môn, quyền truy cập, thời lượng dự kiến, sự phụ thuộc giữa các test case và khả năng hỗ trợ khi có sự cố. Test case có rủi ro cao hoặc cần quyền đặc biệt nên có người dự phòng đã được chuẩn bị.

## 4. Quy trình thực thi và chuyển giao kết quả

### Trước khi chạy

Người thực thi xác nhận đúng build và môi trường, kiểm tra dữ liệu đầu vào, tài khoản, cấu hình và các dịch vụ cần thiết. Nếu điều kiện không đáp ứng, đánh dấu bị chặn hoặc chưa thể chạy theo quy ước dự án, ghi nguyên nhân và báo đầu mối. Không đánh dấu đạt chỉ vì không thể quan sát được lỗi.

### Trong khi chạy

Với mỗi test case, lưu ít nhất:

- Mã test case và mã lượt chạy.
- Phiên bản sản phẩm, môi trường và cấu hình liên quan.
- Thời điểm thực thi và người thực hiện.
- Kết quả mong đợi, kết quả thực tế và trạng thái.
- Bằng chứng đủ để người khác kiểm tra lại.
- Mã defect hoặc mã sự cố môi trường nếu có.

Khi một test case thất bại, người thực thi ghi nhận quan sát và tạo báo cáo theo mẫu. Nếu nhiều test case cùng thất bại sau một dấu hiệu bất thường của môi trường, báo điều phối viên để đánh giá ảnh hưởng chung trước khi tiếp tục chạy hàng loạt.

### Khi kết thúc hoặc bàn giao ca

Người thực thi cập nhật trạng thái của tất cả test case được giao. Với phần chưa hoàn thành, phải ghi rõ bước cuối cùng đã chạy, dữ liệu hoặc tài khoản đang sử dụng, blocker hiện tại và hành động tiếp theo. Người nhận bàn giao xác nhận đã hiểu phạm vi còn lại. Không bàn giao chỉ bằng thông báo chung như “còn vài test chưa chạy”.

## 5. Quy trình tiếp nhận và phân loại defect

Một báo cáo lỗi có chất lượng giúp nhóm phát triển tái hiện vấn đề mà không phải hỏi lại nhiều vòng. Nội dung tối thiểu nên gồm:

1. Tiêu đề mô tả hành vi bất thường và khu vực bị ảnh hưởng.
2. Build, môi trường, thiết bị hoặc trình duyệt liên quan.
3. Tiền điều kiện, dữ liệu kiểm thử và quyền của tài khoản đã dùng.
4. Các bước tái hiện theo thứ tự.
5. Kết quả mong đợi và kết quả thực tế.
6. Tần suất xảy ra: luôn luôn, thỉnh thoảng hay chỉ xảy ra một lần.
7. Bằng chứng: log, ảnh, video, request/response hoặc mã tương quan.
8. Mã test case, mã run và thông tin liên kết đến sự cố môi trường nếu có.

Người tiếp nhận xử lý theo trình tự sau:

**Bước 1 — Xác nhận tiếp nhận.** Ghi nhận thời điểm, người báo cáo và mã tham chiếu. Nếu báo cáo chưa đủ thông tin, yêu cầu bổ sung cụ thể thay vì trả lại chung chung.

**Bước 2 — Kiểm tra tính hợp lệ.** Xác minh báo cáo thuộc phiên bản và phạm vi đang kiểm thử; kiểm tra khả năng tái hiện, lỗi đã tồn tại và các báo cáo trùng lặp.

**Bước 3 — Phân loại nguyên nhân sơ bộ.** Một báo cáo có thể thuộc một trong các nhóm sau:

| Nhóm | Dấu hiệu thường gặp | Hướng xử lý |
|---|---|---|
| Lỗi sản phẩm | Hành vi thực tế khác yêu cầu khi điều kiện kiểm thử hợp lệ | Chuyển Component Owner hoặc Developer |
| Sự cố môi trường | Dịch vụ không sẵn sàng, kết nối lỗi, tài nguyên cạn hoặc cấu hình sai | Liên kết incident và chuyển Environment Owner |
| Vấn đề dữ liệu | Thiếu, sai hoặc hết hiệu lực dữ liệu kiểm thử | Chuyển người sở hữu dữ liệu |
| Lỗi test script hoặc test case | Bước kiểm thử, assertion hoặc dữ liệu tự động hóa sai | Chuyển người sở hữu test suite |
| Thay đổi yêu cầu | Kết quả mong đợi không còn phù hợp với đặc tả mới | Chuyển Product Owner hoặc người quản lý yêu cầu |
| Chưa đủ thông tin | Không thể xác định hành vi hoặc tái hiện | Yêu cầu bổ sung, giữ người tiếp nhận theo dõi |

**Bước 4 — Đánh giá mức độ và độ ưu tiên.** Severity mô tả mức ảnh hưởng của lỗi đến chức năng hoặc người dùng; priority phản ánh thứ tự cần xử lý theo mục tiêu phát hành và nguồn lực. Hai giá trị có liên quan nhưng không đồng nghĩa. Ví dụ, lỗi nghiêm trọng ở chức năng ít được dùng có thể cần đánh giá ưu tiên khác với lỗi có mức ảnh hưởng thấp nhưng chặn toàn bộ quy trình phát hành. Áp dụng thang phân loại đã thống nhất của dự án, không tự tạo thang riêng cho từng người.

**Bước 5 — Chuyển giao có xác nhận.** Gán người hoặc nhóm sở hữu, ghi thời điểm chuyển, kỳ vọng phản hồi và thông tin còn thiếu. Người nhận xác nhận đã tiếp nhận hoặc nêu lý do cần chuyển tiếp.

**Bước 6 — Theo dõi đến khi có kết quả.** Khi bản sửa sẵn sàng, ghi phiên bản chứa bản sửa và điều kiện kiểm thử lại. Defect chỉ được đóng theo tiêu chí của dự án sau khi có kết quả xác minh phù hợp.

Các trạng thái thường gặp gồm New, Triaged, Assigned, In Progress, Fixed, Ready for Retest, Reopened, Deferred, Duplicate và Closed. Tên trạng thái có thể khác giữa các công cụ; điều quan trọng là nhóm hiểu rõ ý nghĩa và điều kiện chuyển trạng thái.

## 6. Xử lý sự cố môi trường trong lúc thực thi

Sự cố môi trường có thể làm gián đoạn nhiều test case và tạo ra kết quả sai lệch. Vì vậy, cần xử lý như một sự kiện có phạm vi ảnh hưởng và lịch sử riêng.

### Nhận diện và ghi nhận

Các dấu hiệu thường gặp gồm:

- Không truy cập được môi trường hoặc một dịch vụ phụ thuộc.
- Tỷ lệ lỗi tăng đột ngột, thời gian phản hồi vượt ngưỡng hoặc tài nguyên cạn.
- Chứng thư, DNS, mạng, tài khoản kỹ thuật hoặc kết nối cơ sở dữ liệu gặp vấn đề.
- Phiên bản triển khai hoặc cấu hình thực tế khác baseline đã công bố.
- Dữ liệu dùng chung bị thay đổi ngoài dự kiến, làm nhiều test case thất bại.

Người phát hiện ghi thời điểm, môi trường, dịch vụ, biểu hiện, phạm vi test bị ảnh hưởng và bằng chứng có sẵn. Điều phối viên và Environment Owner cần được thông báo theo kênh sự cố đã thống nhất.

### Đánh giá phạm vi và tạm dừng phù hợp

Điều phối viên cùng Environment Owner xác định sự cố ảnh hưởng đến một test case, một nhóm chức năng hay toàn bộ môi trường. Tạm dừng phần kiểm thử có kết quả không đáng tin cậy; các test độc lập vẫn có thể tiếp tục nếu không bị ảnh hưởng và điều phối viên xác nhận điều kiện đó.

Các test case bị gián đoạn phải được đánh dấu trạng thái phù hợp, kèm mã incident hoặc ghi chú blocker. Không ghi nhận chúng là Failed do sản phẩm nếu chưa có bằng chứng cho thấy sản phẩm là nguyên nhân.

### Điều tra, khôi phục và xác minh

Environment Owner kiểm tra các thay đổi gần nhất, log, metric, trace, tình trạng dịch vụ và cấu hình. Nếu cần thay đổi môi trường, phải ghi:

- Nội dung và lý do thay đổi.
- Người thực hiện, thời điểm và phạm vi.
- Giá trị trước và sau thay đổi hoặc phiên bản được triển khai.
- Kết quả kiểm tra sau thay đổi.
- Khả năng hoàn tác nếu thay đổi gây tác động ngoài dự kiến.

Sau khi khôi phục, Environment Owner thông báo môi trường đã sẵn sàng và cung cấp bằng chứng kiểm tra sức khỏe. Điều phối viên quyết định thời điểm tiếp tục. Người thực thi chạy lại các test case bị ảnh hưởng theo quy tắc retest hoặc regression, đồng thời liên kết kết quả mới với incident ban đầu.

Nếu test case tiếp tục thất bại trên môi trường đã ổn định và điều kiện hợp lệ, Defect Triage Owner đánh giá lại báo cáo như một lỗi sản phẩm tiềm năng. Việc môi trường từng gặp sự cố không loại trừ khả năng đồng thời tồn tại lỗi sản phẩm.

### Kết thúc sự cố

Chỉ đóng incident khi dịch vụ đã được xác minh, người liên quan đã được thông báo, các test bị ảnh hưởng đã có kế hoạch chạy lại và thay đổi môi trường đã được ghi nhận. Nếu nguyên nhân chưa được xác định đầy đủ, ghi rõ phần còn chưa rõ và hành động phòng ngừa tiếp theo.

## 7. Ví dụ phối hợp giữa các vai trò

Giả sử trong lượt chạy hồi quy trên môi trường QA-02, nhiều test case đăng nhập nhận phản hồi 503 trong cùng khoảng thời gian.

1. **Test Executor** ghi lại thời điểm, mã phản hồi, request ID, build, môi trường và các test case bị ảnh hưởng. Người này đánh dấu các test liên quan là Blocked theo quy ước và báo điều phối viên.
2. **Test Lead** đánh giá phạm vi, tạm dừng nhóm test phụ thuộc vào dịch vụ đăng nhập và mở hoặc yêu cầu mở incident môi trường.
3. **Environment Owner** kiểm tra trạng thái dịch vụ, log và các thay đổi triển khai gần nhất; xác định nguyên nhân, khôi phục dịch vụ và ghi lại thao tác.
4. **Test Lead** xác nhận có thể tiếp tục sau khi nhận được kết quả kiểm tra sức khỏe môi trường.
5. **Test Executor** chạy lại các test case bị ảnh hưởng, lưu kết quả mới và liên kết với incident.
6. Nếu một test case vẫn tái hiện sai lệch sau khi dịch vụ ổn định, **Defect Triage Owner** kiểm tra báo cáo, loại trừ khả năng lỗi môi trường và chuyển defect cho **Developer** phù hợp.
7. Sau khi bản sửa được triển khai, QA chạy retest và regression liên quan. Defect được đóng khi kết quả xác minh đáp ứng tiêu chí của dự án; incident môi trường được đóng theo tiêu chí khôi phục riêng.

Ví dụ này cho thấy một hiện tượng có thể bắt đầu như sự cố môi trường rồi phát sinh một defect độc lập. Việc giữ liên kết giữa run, test case, incident và defect giúp truy vết đầy đủ mà không gộp các trách nhiệm khác nhau vào một bản ghi.

## 8. Phối hợp với CI/CD và bảo trì test suite

Trong pipeline CI/CD, phân công cần được thể hiện bằng quy tắc định tuyến có thể dự đoán:

- Mỗi pipeline hoặc test suite có nhóm sở hữu và người nhận cảnh báo.
- Mỗi môi trường chạy tự động có Environment Owner hoặc nhóm trực chịu trách nhiệm.
- Kết quả job phải lưu build, commit, cấu hình, thời điểm, log và mã test case.
- Lỗi hạ tầng hoặc runner được chuyển đến nhóm vận hành; lỗi assertion được chuyển đến nhóm sở hữu test hoặc sản phẩm sau bước xác minh.
- Test flaky cần có người sở hữu điều tra, bằng chứng về tần suất và kế hoạch khắc phục. Không retry vô hạn để che khuất lỗi và không quarantine test mà không ghi lý do, phạm vi cùng thời hạn xem xét.
- Sau khi môi trường hoặc test suite được sửa, chạy lại đúng phạm vi bị ảnh hưởng và bổ sung regression cần thiết.

Một cảnh báo CI chỉ có nội dung “pipeline failed” là chưa đủ để phân công. Cảnh báo nên chỉ ra job, suite, test case, build, môi trường, loại lỗi sơ bộ và liên kết đến log. Khi phân loại tự động chưa chắc chắn, định tuyến về đầu mối triage thay vì tự gán nguyên nhân cho một nhóm.

## 9. Theo dõi tiến độ và chất lượng bàn giao

Điều phối viên nên theo dõi các chỉ số giúp phát hiện điểm nghẽn trong quá trình thực thi:

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Tỷ lệ test đã chạy | Mức độ hoàn thành phạm vi được giao | Phát hiện chậm tiến độ hoặc thiếu năng lực thực thi |
| Tỷ lệ Pass/Fail/Blocked | Phân bố kết quả của lượt chạy | Phân biệt chất lượng sản phẩm với tác động môi trường |
| Thời gian tiếp nhận defect | Khoảng thời gian từ lúc báo cáo đến khi được triage | Đánh giá tốc độ phản hồi của đầu mối |
| Thời gian gán chủ sở hữu | Khoảng thời gian defect hoặc incident ở trạng thái chưa có người nhận | Phát hiện điểm nghẽn bàn giao |
| Thời gian khôi phục môi trường | Thời gian từ lúc xác nhận incident đến khi môi trường sẵn sàng | Đánh giá khả năng vận hành môi trường |
| Tỷ lệ tái mở defect | Tỷ lệ lỗi phải mở lại sau khi xác minh | Phát hiện vấn đề về chất lượng sửa lỗi hoặc tiêu chí retest |
| Tỷ lệ test flaky | Tỷ lệ test có kết quả không ổn định trong điều kiện tương đương | Ưu tiên bảo trì test suite |

Không dùng một chỉ số riêng lẻ để kết luận chất lượng của cá nhân. Ví dụ, số lượng defect cao có thể phản ánh phạm vi kiểm thử rộng hoặc khả năng phát hiện tốt; tỷ lệ Blocked cao có thể do môi trường không ổn định. Cần đọc chỉ số cùng bối cảnh, xu hướng và bằng chứng.

Trước khi kết thúc lượt chạy, điều phối viên xác nhận:

- Tất cả test case được giao có trạng thái cuối cùng hoặc lý do chưa hoàn thành.
- Defect và incident còn mở đều có chủ sở hữu, mức độ, hành động tiếp theo và thời điểm cập nhật.
- Kết quả retest và regression đã liên kết với bản sửa hoặc incident liên quan.
- Bằng chứng có thể truy cập và gắn với đúng run, build, môi trường.
- Rủi ro còn lại, phạm vi chưa kiểm thử và điều kiện chấp nhận đã được thông báo cho bên quyết định.

## 10. Danh sách kiểm tra nhanh

**Trước lượt chạy**

- [ ] Đã xác định Test Lead và người thay thế.
- [ ] Mỗi nhóm test case đã có Test Executor.
- [ ] Đã chỉ định Defect Triage Owner và kênh tiếp nhận lỗi.
- [ ] Đã chỉ định Environment Owner và đầu mối hỗ trợ.
- [ ] Build, môi trường, dữ liệu, quyền truy cập và nơi lưu bằng chứng đã được xác nhận.
- [ ] Quy tắc dừng, báo blocker và bàn giao ca đã được thống nhất.

**Trong lượt chạy**

- [ ] Người thực thi ghi đúng build, môi trường, kết quả và bằng chứng.
- [ ] Báo cáo lỗi có bước tái hiện và thông tin cần thiết.
- [ ] Defect và incident được phân loại, gán người nhận và theo dõi.
- [ ] Test bị ảnh hưởng bởi môi trường được đánh dấu đúng trạng thái.
- [ ] Mọi thay đổi môi trường đều có lịch sử và kết quả xác minh.

**Khi kết thúc**

- [ ] Test case đã được cập nhật trạng thái cuối cùng.
- [ ] Test bị gián đoạn đã có kế hoạch chạy lại hoặc lý do không chạy lại.
- [ ] Defect và incident còn mở có người chịu trách nhiệm và bước tiếp theo.
- [ ] Kết quả retest/regression và bằng chứng đã được liên kết.
- [ ] Rủi ro còn lại đã được tổng hợp để hỗ trợ quyết định phát hành.

Khi các trách nhiệm được chỉ định rõ, thông tin được bàn giao đầy đủ và kết quả được liên kết xuyên suốt giữa test run, defect và incident môi trường, nhóm có thể tổ chức các đợt kiểm thử có thể tái lập, xử lý thất bại đúng đầu mối và duy trì test suite đáng tin cậy trong quy trình CI/CD.

