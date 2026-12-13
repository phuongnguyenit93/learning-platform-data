# Nguyên nhân phát sinh, chi phí trì hoãn và tác động thay đổi

Nợ kỹ thuật (technical debt) là phần chi phí phát triển hoặc bảo trì trong tương lai phát sinh từ những lựa chọn kỹ thuật khiến hệ thống khó hiểu, khó kiểm thử, khó thay đổi hoặc khó vận hành hơn mức cần thiết. Nợ có thể xuất hiện khi nhóm chủ động chọn giải pháp ngắn hạn để đáp ứng thời hạn, nhưng cũng có thể tích lũy ngoài ý muốn do thiếu hiểu biết, thiết kế yếu, thay đổi liên tục hoặc môi trường phát triển không hỗ trợ bảo trì tốt.

Ẩn dụ “nợ” nhấn mạnh rằng một quyết định có thể giúp giao hàng nhanh hôm nay nhưng tạo thêm chi phí cho những lần thay đổi sau. Chi phí này thường được gọi là **lãi của nợ kỹ thuật**: mỗi lần nhóm phải đọc lại logic rối, sửa nhiều nơi, né một giới hạn cũ hoặc xử lý lỗi phát sinh, công việc mới trở nên tốn thời gian và rủi ro hơn.

Trong Continuous Inspection, các dấu hiệu như code smell, duplication, complexity cao, coverage thiếu ở logic quan trọng và phát hiện lặp lại giúp nhận diện khu vực có nguy cơ tích lũy nợ. Chúng là bằng chứng để điều tra và ưu tiên, không phải một phép đo tuyệt đối cho toàn bộ nợ kỹ thuật.

## 1. Hiểu nợ kỹ thuật và các thành phần của nó

Có thể nhìn nợ kỹ thuật qua ba khía cạnh:

- **Nguyên nhân gốc:** quyết định, giới hạn hoặc điều kiện khiến mã và kiến trúc khó bảo trì.
- **Phần nợ gốc (principal):** công sức ước tính cần bỏ ra để sửa hoặc cải thiện vấn đề đã biết.
- **Chi phí phát sinh (interest):** thời gian, công sức, rủi ro và cơ hội bị mất khi tiếp tục phát triển trên nền tảng có vấn đề.

Ví dụ, một quy tắc tính phí được sao chép ở năm module. Phần nợ gốc có thể là công sức xác định các bản sao, thống nhất quy tắc và đưa logic về một nơi phù hợp. Lãi phát sinh mỗi khi quy tắc thay đổi: lập trình viên phải tìm và sửa nhiều vị trí, reviewer phải kiểm tra các bản sao, và nguy cơ cập nhật thiếu một nơi làm tăng.

Nợ kỹ thuật không đồng nghĩa với mọi đoạn mã cũ, mọi code smell hoặc mọi quyết định chưa hoàn hảo. Một giải pháp đơn giản, có chủ đích và dễ thay thế có thể là lựa chọn hợp lý. Nợ trở nên đáng quan tâm khi chi phí duy trì và rủi ro của nó vượt quá lợi ích mà quyết định ban đầu mang lại.

### Nợ kỹ thuật và lỗi phần mềm khác nhau thế nào?

| Khái niệm | Bản chất | Ví dụ |
|---|---|---|
| Bug | Hành vi hiện tại không đáp ứng yêu cầu hoặc hợp đồng | Hệ thống tính sai tổng tiền ở một trường hợp |
| Vulnerability | Điểm yếu có thể bị khai thác để ảnh hưởng bảo mật | Endpoint thiếu kiểm soát quyền truy cập |
| Code smell | Dấu hiệu cấu trúc có thể làm tăng chi phí bảo trì | Hàm quá dài, điều kiện lồng sâu |
| Technical debt | Chi phí tương lai phát sinh từ lựa chọn hoặc trạng thái kỹ thuật cần cải thiện | Nhiều module phụ thuộc vào một lớp cũ khó thay đổi |

Một bug có thể đồng thời là biểu hiện của nợ kỹ thuật nếu nguyên nhân đến từ cấu trúc khó kiểm soát. Một code smell cũng có thể chưa gây lỗi hoặc chưa đáng ưu tiên nếu khu vực đó hiếm khi thay đổi và tác động thấp. Cần phân loại theo bản chất và hậu quả thay vì gọi mọi cảnh báo là nợ kỹ thuật.

## 2. Những nguyên nhân thường làm nợ kỹ thuật phát sinh

Nợ kỹ thuật có thể hình thành từ quyết định cá nhân, cách tổ chức công việc, kiến trúc hoặc môi trường vận hành. Thường gặp nhất là các nhóm sau:

### Áp lực thời gian và lựa chọn ngắn hạn

Nhóm có thể tạm bỏ qua một phần refactor, kiểm thử hoặc tài liệu để đáp ứng mốc phát hành. Đây có thể là quyết định hợp lý nếu phạm vi được giới hạn, rủi ro được hiểu và có kế hoạch xử lý sau đó.

Nợ trở nên nguy hiểm khi “tạm thời” không có người phụ trách hoặc thời hạn xem xét. Nhiều giải pháp tạm tích lũy có thể trở thành cấu trúc mặc định của hệ thống.

### Thiết kế và kiến trúc không phù hợp

Một module có thể gánh quá nhiều trách nhiệm, các lớp phụ thuộc vòng tròn hoặc logic nghiệp vụ bị phân tán ở nhiều nơi. Ban đầu, cách làm này có thể giúp triển khai nhanh, nhưng về sau thay đổi một quy tắc phải sửa nhiều thành phần và tăng nguy cơ gây lỗi.

### Thiếu kiểm thử hoặc kiểm thử không đủ giá trị

Mã mới không có test phù hợp khiến nhóm ngại thay đổi vì không biết hành vi cũ có bị phá vỡ hay không. Coverage thấp ở luồng quan trọng, assertion yếu hoặc test không ổn định đều làm tăng chi phí xác minh mỗi lần sửa.

Coverage cao cũng không tự chứng minh nợ kiểm thử đã được giải quyết. Cần xem test có kiểm tra hành vi, nhánh nghiệp vụ và trường hợp biên hay không.

### Sao chép mã và thiếu ranh giới dùng chung

Logic giống nhau được sao chép qua nhiều module có thể dẫn tới các bản triển khai lệch nhau. Khi quy tắc thay đổi, nhóm phải tìm và cập nhật từng bản sao. Ngược lại, tạo abstraction dùng chung quá sớm hoặc gom các chính sách khác nhau vào một lớp cũng có thể tạo coupling không cần thiết.

### Thiếu chuẩn và quy trình kiểm tra nhất quán

Nếu mỗi thành viên dùng formatter, rule, phiên bản công cụ hoặc cách review khác nhau, chất lượng mã trở nên không đồng đều. Những cảnh báo bị bỏ qua lâu ngày hoặc không có người chịu trách nhiệm cũng khiến nợ tích lũy mà không được nhìn thấy.

### Công nghệ hoặc dependency lỗi thời

Thư viện không còn được hỗ trợ, runtime cũ hoặc nền tảng triển khai khó nâng cấp có thể làm tăng rủi ro bảo mật và chi phí vận hành. Việc nâng cấp muộn thường khó hơn vì khoảng cách phiên bản lớn và có nhiều thay đổi không tương thích.

### Thiếu hiểu biết về miền nghiệp vụ

Mã có thể phản ánh sai khái niệm hoặc quy tắc nghiệp vụ vì nhóm chưa hiểu đủ yêu cầu. Sau đó, các ngoại lệ và điều kiện bổ sung được chắp vào để xử lý từng trường hợp, khiến logic ngày càng phức tạp.

## 3. Nợ kỹ thuật có chủ đích và nợ ngoài ý muốn

Không phải mọi khoản nợ đều phát sinh theo cùng cách.

| Loại | Cách hình thành | Cách quản lý |
|---|---|---|
| Nợ có chủ đích, được ghi nhận | Nhóm chọn giải pháp ngắn hạn và hiểu rõ đánh đổi | Ghi lý do, phạm vi, người phụ trách, rủi ro và ngày xem xét |
| Nợ có chủ đích nhưng không được theo dõi | Nhóm biết cần cải thiện nhưng không tạo công việc hoặc mốc xử lý | Đưa vào backlog, ước lượng lãi và xác định ưu tiên |
| Nợ ngoài ý muốn | Thiết kế hoặc mã trở nên khó bảo trì mà nhóm không nhận ra lúc tạo | Dùng review, inspection và phản hồi vận hành để tìm nguyên nhân |
| Nợ do thay đổi bối cảnh | Giải pháp từng phù hợp nhưng không còn phù hợp với quy mô hoặc yêu cầu mới | Đánh giá lại kiến trúc, công nghệ và giả định ban đầu |

Một quyết định ngắn hạn chỉ có thể quản lý được khi nhóm minh bạch về đánh đổi. Ghi nhận nợ không phải giấy phép để bỏ qua chất lượng; nó giúp tổ chức quyết định khi nào cần trả nợ dựa trên tác động và nguồn lực.

## 4. Chi phí trì hoãn: vì sao để nợ lâu thường đắt hơn?

Khi một vấn đề tồn tại lâu, chi phí sửa có thể tăng vì nhiều thành phần khác đã phụ thuộc vào nó. Người hiểu rõ bối cảnh ban đầu có thể đã chuyển nhóm; tài liệu có thể lỗi thời; test không còn phản ánh hành vi; và các bản sao đã phát triển theo những hướng khác nhau.

Chi phí trì hoãn thường xuất hiện dưới các dạng:

- **Chi phí tìm hiểu:** lập trình viên phải đọc nhiều lớp hoặc lần theo nhiều module trước khi sửa.
- **Chi phí phối hợp:** nhiều nhóm cần thống nhất thay đổi vì logic hoặc dữ liệu được chia sẻ.
- **Chi phí kiểm thử:** phạm vi hồi quy rộng hơn vì không có ranh giới trách nhiệm rõ.
- **Chi phí sửa lỗi:** cùng một vấn đề có thể xuất hiện ở nhiều vị trí hoặc gây lỗi dây chuyền.
- **Chi phí cơ hội:** thời gian dành cho xử lý nợ làm chậm tính năng mới và cải tiến khác.
- **Chi phí rủi ro:** thay đổi trở nên khó dự đoán, tăng khả năng sự cố hoặc gián đoạn dịch vụ.

### Ví dụ: logic giá bị sao chép

Ban đầu, một quy tắc tính phí được sao chép trong hai module. Sửa hai nơi có thể chỉ mất ít thời gian. Sau một thời gian, quy tắc được sao chép sang nhiều module hơn, mỗi nơi thêm một ngoại lệ riêng. Khi chính sách giá thay đổi, nhóm phải xác định phiên bản nào đúng, đồng bộ các nơi và kiểm tra nhiều luồng nghiệp vụ.

Chi phí sửa không tăng chỉ vì số dòng mã nhiều hơn. Nó tăng do số phụ thuộc, số biến thể và phạm vi kiểm thử mở rộng.

### Lãi của nợ không phải lúc nào cũng tăng đều

Một khoản nợ có thể ít gây ảnh hưởng khi module ổn định và hiếm thay đổi. Nhưng nếu sản phẩm mở rộng hoặc yêu cầu mới liên tục tác động tới module đó, chi phí phát sinh có thể tăng nhanh.

Vì vậy, không nên chỉ ưu tiên khoản nợ có tuổi đời lâu nhất. Hãy xem tần suất thay đổi, mức độ quan trọng của thành phần và chi phí thực tế mà nhóm đang phải trả.

## 5. Tác động của nợ kỹ thuật tới thay đổi phần mềm

Nợ kỹ thuật ảnh hưởng tới toàn bộ vòng đời thay đổi, từ lúc hiểu yêu cầu đến khi triển khai và vận hành.

| Giai đoạn | Tác động thường gặp |
|---|---|
| Phân tích yêu cầu | Khó xác định thành phần nào sở hữu quy tắc nghiệp vụ; nhiều ngoại lệ cũ cần được hiểu trước |
| Thiết kế | Phải làm việc quanh giới hạn kiến trúc; khó chọn ranh giới module phù hợp |
| Lập trình | Sửa nhiều nơi, điều kiện lồng sâu, logic dùng chung không rõ ràng |
| Code review | Reviewer cần nhiều thời gian để lần theo luồng và đánh giá tác động |
| Kiểm thử | Khó cô lập thành phần, thiếu test hồi quy hoặc test không ổn định |
| Tích hợp và triển khai | Phụ thuộc phiên bản hoặc cấu hình cũ làm tăng rủi ro release |
| Vận hành | Sự cố khó chẩn đoán, khôi phục hoặc thay đổi cấu hình |

Một thay đổi nhỏ về yêu cầu có thể trở thành công việc lớn nếu phải sửa nhiều module, cập nhật dữ liệu, đồng bộ API và kiểm tra các hành vi cũ không được tài liệu hóa.

### Tốc độ phát triển có thể suy giảm dù nhóm vẫn làm việc nhiều

Khi nợ tích lũy, thời gian dành cho việc hiểu và né tránh cấu trúc cũ tăng lên. Nhóm có thể vẫn đóng nhiều ticket nhưng mỗi thay đổi mất nhiều ngày hơn, số lỗi hồi quy tăng hoặc cần nhiều vòng review hơn.

Do đó, cần theo dõi cả tốc độ giao hàng và chi phí thay đổi. Chỉ nhìn số lượng tính năng hoàn thành có thể che giấu việc hệ thống ngày càng khó bảo trì.

## 6. Dùng bằng chứng để nhận diện nợ kỹ thuật

Continuous Inspection giúp nhóm phát hiện các dấu hiệu có thể liên quan tới nợ kỹ thuật ngay khi mã được commit hoặc đưa vào pull request.

| Nguồn bằng chứng | Dấu hiệu | Điều cần điều tra |
|---|---|---|
| Code smells | Hàm dài, nesting sâu, trách nhiệm trộn lẫn | Có thể tách trách nhiệm hoặc làm rõ luồng không? |
| Duplication | Nhiều đoạn mã tương tự | Các đoạn có cùng ý nghĩa nghiệp vụ và thay đổi cùng nhau không? |
| Complexity | Nhiều nhánh hoặc luồng khó theo dõi | Có logic nào khó kiểm thử hoặc dễ bỏ sót không? |
| Coverage và test report | Mã quan trọng chưa được thực thi hoặc test thất bại | Thiếu test, assertion yếu hay lỗi môi trường? |
| Bug findings | Mẫu mã có khả năng gây lỗi | Phát hiện có hợp lệ và ảnh hưởng tới luồng nào? |
| Security findings | Vulnerability, hotspot hoặc dependency có rủi ro | Có thể khai thác trong bối cảnh thực tế không? |
| Lịch sử thay đổi | Một file thường xuyên sửa cùng lỗi hoặc nhiều pull request | Khu vực này có hotspot bảo trì cần cải thiện không? |
| Dữ liệu vận hành | Sự cố lặp lại, thời gian khôi phục dài | Nguyên nhân có liên quan tới thiết kế, khả năng quan sát hoặc dependency không? |

Không nên tự động cộng mọi code smell, bug hoặc vulnerability thành một con số “technical debt” duy nhất. Một số công cụ có ước lượng remediation effort theo rule; đó là mô hình của công cụ, không phải toàn bộ chi phí kinh doanh và vận hành.

### Kết hợp metrics với lịch sử thay đổi

Một module có complexity cao nhưng hiếm khi thay đổi có thể ít tốn chi phí hơn module có complexity trung bình nhưng được sửa liên tục. Khi có dữ liệu, hãy kết hợp:

- Tần suất commit hoặc pull request chạm vào module.
- Số lần lỗi hồi quy hoặc sự cố liên quan.
- Thời gian trung bình để review và hoàn thành thay đổi.
- Số lượng phát hiện mới và thời gian tồn đọng.
- Mức độ phụ thuộc của các thành phần khác vào module.

Các dữ liệu này giúp đánh giá nơi nợ kỹ thuật đang tạo ra chi phí thực tế.

## 7. Ước lượng phần nợ gốc và chi phí phát sinh

Ước lượng nợ kỹ thuật nên đủ rõ để hỗ trợ quyết định, nhưng không tạo cảm giác chính xác giả tạo.

### Ước lượng phần nợ gốc

Phần nợ gốc có thể được ước lượng bằng công việc cần thực hiện để giải quyết vấn đề:

- Hiểu và xác nhận phạm vi.
- Thiết kế cách sửa.
- Thực hiện refactor hoặc nâng cấp.
- Bổ sung test và dữ liệu kiểm thử.
- Cập nhật tài liệu, cấu hình và tích hợp.
- Review, triển khai và theo dõi sau thay đổi.

Một số công cụ phân tích ước lượng remediation effort cho từng code smell hoặc issue. Hãy hiểu cách công cụ tính con số đó và tránh xem nó là dự báo chính xác về thời gian thực tế. Công sức thực tế phụ thuộc kiến trúc, người thực hiện, test, phối hợp và rủi ro triển khai.

### Ước lượng chi phí phát sinh

Lãi của nợ có thể được nhìn qua công việc lặp lại do vấn đề gây ra:

- Mỗi lần thay đổi phải sửa bao nhiêu vị trí?
- Mỗi lần review cần thêm bao nhiêu thời gian?
- Có bao nhiêu lỗi phát sinh do các bản sao không đồng bộ?
- Test hồi quy mất bao lâu?
- Có bao nhiêu công việc bị trì hoãn vì module khó thay đổi?
- Sự cố liên quan làm mất bao nhiêu thời gian khôi phục?

Không phải lúc nào cũng cần quy đổi mọi yếu tố thành tiền. Một mô tả định tính kèm số liệu thực tế và ví dụ sự cố có thể đủ để nhóm so sánh ưu tiên.

### Ví dụ bảng ghi nhận nợ

| Vấn đề | Phần nợ gốc ước lượng | Chi phí phát sinh quan sát được | Mức ưu tiên ban đầu |
|---|---|---|---|
| Logic tính phí bị sao chép ở 5 module | 3–5 ngày để hợp nhất và kiểm thử | Mỗi thay đổi chính sách phải cập nhật nhiều nơi; từng xảy ra sai lệch | Cao |
| Module báo cáo có hàm phức tạp | 1–2 ngày để tách và bổ sung test | Review chậm, sửa một nhánh có nguy cơ ảnh hưởng nhánh khác | Trung bình |
| Dependency cũ không còn hỗ trợ | Phụ thuộc đánh giá tương thích và nâng cấp | Rủi ro bảo mật, khó nhận bản vá | Cao |
| Tài liệu cấu hình chưa cập nhật | Nửa ngày để xác minh và sửa tài liệu | Mất thời gian onboarding và điều tra môi trường | Thấp đến trung bình |

Các thời lượng trong bảng chỉ là ví dụ minh họa. Nhóm cần ước lượng trên cơ sở hiểu biết thực tế, không dùng số này làm chuẩn chung.

## 8. Ưu tiên trả nợ kỹ thuật

Không thể xử lý mọi khoản nợ cùng lúc. Nên ưu tiên dựa trên tác động, tần suất thay đổi, rủi ro và chi phí trì hoãn.

Một khung đánh giá định tính có thể dùng:

| Yếu tố | Câu hỏi |
|---|---|
| Tác động nghiệp vụ | Vấn đề ảnh hưởng luồng doanh thu, dữ liệu, người dùng hoặc vận hành nào? |
| Tần suất thay đổi | Thành phần có thường xuyên nhận yêu cầu mới không? |
| Chi phí phát sinh | Nhóm đang mất bao nhiêu thời gian để làm việc quanh vấn đề? |
| Rủi ro | Có nguy cơ bug, bảo mật, dữ liệu hoặc sự cố production không? |
| Phạm vi ảnh hưởng | Bao nhiêu module hoặc nhóm bị phụ thuộc? |
| Chi phí xử lý | Cần bao nhiêu công sức, thời gian và phối hợp? |
| Khả năng giảm thiểu | Có cách giới hạn rủi ro trước khi refactor toàn diện không? |

Một cách phân loại hành động:

- **Xử lý ngay:** nợ liên quan tới lỗ hổng nghiêm trọng, lỗi dữ liệu hoặc rủi ro vận hành cao.
- **Lên kế hoạch gần:** khu vực thường xuyên thay đổi, duplication gây sai lệch hoặc complexity làm tăng lỗi hồi quy.
- **Kết hợp với công việc tính năng:** refactor một phần khi đang sửa đúng khu vực đó, nếu phạm vi và test cho phép.
- **Theo dõi:** vấn đề có tác động thấp, ít thay đổi và chi phí xử lý hiện tại lớn hơn lợi ích dự kiến.

Không nên ưu tiên chỉ theo tuổi nợ, số lượng cảnh báo hoặc remediation effort do scanner ước lượng. Một khoản nợ nhỏ nhưng nằm trên đường đi thanh toán hoặc xác thực có thể quan trọng hơn một module cũ ít được sử dụng.

## 9. Trả nợ kỹ thuật trong công việc hằng ngày

Trả nợ kỹ thuật không nhất thiết phải là một dự án refactor lớn. Nhóm có thể kết hợp cải thiện vào các thay đổi đang diễn ra:

- Khi sửa hàm phức tạp, làm rõ predicate và bổ sung test cho nhánh liên quan.
- Khi phát hiện logic bị sao chép trong khu vực đang thay đổi, xem xét hợp nhất nếu các quy tắc thực sự giống nhau.
- Khi thêm API, thiết lập ranh giới trách nhiệm và kiểm tra quyền truy cập ngay từ đầu.
- Khi nâng cấp dependency, cập nhật lockfile, kiểm thử tương thích và loại bỏ workaround không còn cần.
- Khi sửa lỗi production, thêm test hồi quy và xem xét nguyên nhân cấu trúc nếu lỗi có thể lặp lại.

Có thể dành một phần dung lượng của mỗi chu kỳ cho nợ kỹ thuật, hoặc gắn công việc cải thiện với các mục tiêu sản phẩm. Tỷ lệ thời gian cụ thể phụ thuộc mức nợ, rủi ro và kế hoạch phát hành; không có một tỷ lệ cố định phù hợp cho mọi nhóm.

### Tránh refactor quá rộng

Một đợt refactor lớn có thể tạo ra nhiều thay đổi đồng thời, làm reviewer khó hiểu và tăng rủi ro merge. Nên chia theo ranh giới nhỏ, có test bảo vệ và đo kết quả sau mỗi bước.

Nếu cần thay đổi kiến trúc rộng, hãy xác định phạm vi, thứ tự chuyển đổi, khả năng tương thích và phương án rollback. Không nên bắt đầu chỉ vì một chỉ số complexity vượt ngưỡng mà chưa hiểu nguyên nhân.

## 10. Theo dõi kết quả sau khi trả nợ

Một khoản nợ chỉ được coi là cải thiện khi nhóm có bằng chứng rằng chi phí hoặc rủi ro đã giảm.

Có thể theo dõi:

| Chỉ số | Dùng để đánh giá |
|---|---|
| Remediation effort thực tế | So sánh công sức sửa với ước lượng ban đầu |
| Duplication trên mã mới và khu vực liên quan | Xác nhận logic trùng lặp đã giảm trong cùng scope |
| Complexity theo hàm/module | Xác định luồng có dễ hiểu hơn và độ phức tạp không chỉ chuyển sang nơi khác |
| Test coverage và kết quả test | Kiểm tra vùng logic quan trọng được bảo vệ tốt hơn |
| Thời gian review và thay đổi | Xem nhóm có thể hoàn thành thay đổi nhanh hơn không |
| Bug hồi quy và sự cố liên quan | Xem rủi ro thực tế có giảm không |
| Tần suất phát hiện lặp lại | Xác định nguyên nhân gốc hoặc rule chưa được xử lý triệt để |

Cần so sánh trên cùng phạm vi, baseline và cấu hình. Nếu scanner hoặc cách đo thay đổi giữa hai lần, sự khác biệt của metrics có thể đến từ công cụ chứ không phải chất lượng mã.

## 11. Ví dụ: xử lý nợ kỹ thuật trong module tính giá

Một module tính giá có các dấu hiệu:

- Quy tắc giảm giá bị sao chép ở nhiều service.
- Một hàm tính tổng có nhiều điều kiện lồng nhau.
- Test chỉ bao phủ luồng thành công.
- Mỗi lần thay đổi chính sách, nhóm phải cập nhật nhiều vị trí và từng bỏ sót một bản sao.

Nhóm có thể xử lý theo chu trình:

1. **Thu thập bằng chứng:** dùng báo cáo duplication, complexity, test và lịch sử pull request để xác định vị trí và tác động.
2. **Xác định nguyên nhân:** các service đang tự triển khai cùng một chính sách vì chưa có ranh giới rõ cho pricing policy.
3. **Ước lượng:** xác định phần công sức để thống nhất quy tắc, tạo thành phần dùng chung phù hợp và bổ sung test.
4. **Ưu tiên:** chọn xử lý vì module thường xuyên thay đổi và đã có sai lệch nghiệp vụ.
5. **Refactor từng bước:** tách predicate, đặt tên rõ, đưa logic thực sự dùng chung về pricing policy và giữ các quy tắc khác biệt riêng.
6. **Bổ sung kiểm thử:** kiểm tra thành viên, đơn hàng dưới ngưỡng, đúng ngưỡng, mặt hàng bị loại trừ và trường hợp dữ liệu không hợp lệ.
7. **Chạy Continuous Inspection:** phân tích lại coverage, duplication, complexity và các phát hiện liên quan.
8. **Đánh giá sau thay đổi:** kiểm tra việc cập nhật chính sách có còn cần sửa nhiều module hay không, thời gian review và nguy cơ sai lệch đã giảm chưa.

Kết quả tốt không chỉ là duplication giảm. Nhóm cần xác nhận các quy tắc nghiệp vụ vẫn đúng, trách nhiệm được phân chia hợp lý và thay đổi tiếp theo dễ thực hiện hơn.

## 12. Kết hợp Quality Profile và Quality Gate để ngăn nợ mới

Quality Profile xác định rule được áp dụng; Quality Gate đặt điều kiện để đánh giá kết quả phân tích. Hai cơ chế này giúp nhóm kiểm soát nợ mới phát sinh trong commit và pull request.

Một chính sách có thể:

- Chặn vulnerability mới thuộc mức nghiêm trọng đã thống nhất.
- Yêu cầu coverage mã mới đạt mục tiêu phù hợp.
- Giới hạn duplication trên mã mới.
- Theo dõi complexity hoặc code smell vượt ngưỡng để yêu cầu review.
- Yêu cầu test và build đạt trước khi merge.

Với dự án có nhiều nợ cũ, nhóm thường tập trung gate vào mã mới để không tiếp tục làm tình trạng xấu đi. Nợ cũ được theo dõi trong backlog và xử lý theo ưu tiên. Điều này không có nghĩa bỏ qua vấn đề cũ có rủi ro cao; các vấn đề bảo mật hoặc vận hành nghiêm trọng vẫn cần được xử lý theo chính sách rủi ro.

Quality Gate không thể tự thay thế quyết định kỹ thuật. Một metric đạt không chứng minh thiết kế tốt, và một metric không đạt không tự chỉ ra giải pháp refactor. Cần review phát hiện, xác minh bằng chứng và lựa chọn hành động phù hợp.

## 13. Quản lý backlog nợ kỹ thuật

Một mục nợ kỹ thuật nên mô tả vấn đề đủ rõ để người khác có thể hiểu và ước lượng:

| Trường | Nội dung nên ghi |
|---|---|
| Tiêu đề | Khu vực và vấn đề cụ thể |
| Bằng chứng | Finding ID, file/module, metrics, lịch sử thay đổi hoặc sự cố |
| Nguyên nhân | Vì sao vấn đề phát sinh hoặc tiếp tục tồn tại |
| Tác động | Chi phí thay đổi, rủi ro, nhóm hoặc luồng nghiệp vụ bị ảnh hưởng |
| Phần nợ gốc | Công việc cần làm và ước lượng |
| Chi phí trì hoãn | Công việc lặp lại, thời gian hoặc sự cố đã quan sát |
| Ưu tiên | Dựa trên tác động, likelihood, tần suất thay đổi và rủi ro |
| Owner | Người hoặc nhóm chịu trách nhiệm |
| Điều kiện hoàn tất | Test, metrics, hành vi hoặc bằng chứng cần đạt |
| Ngày xem xét | Mốc đánh giá lại nếu chưa xử lý |

Backlog nên được xem lại định kỳ. Có thể gộp các finding cùng nguyên nhân thành một công việc có phạm vi rõ, tránh tạo hàng chục ticket trùng lặp cho cùng một vấn đề kiến trúc.

## 14. Những sai lầm khi quản lý nợ kỹ thuật

| Sai lầm | Hệ quả | Cách tránh |
|---|---|---|
| Coi mọi code smell là khoản nợ cần trả ngay | Backlog phình to và mất tập trung | Ưu tiên theo tác động, tần suất thay đổi và chi phí phát sinh |
| Chỉ xử lý nợ khi có thời gian rảnh | Việc cải thiện liên tục bị trì hoãn | Gắn nợ với kế hoạch sản phẩm và thay đổi đang diễn ra |
| Chỉ nhìn remediation effort của scanner | Đánh giá thiếu chi phí phối hợp, test và vận hành | Kết hợp ước lượng công cụ với bối cảnh thực tế |
| Refactor toàn bộ hệ thống cùng lúc | Rủi ro và chi phí review tăng | Chia thành bước nhỏ theo ranh giới có thể xác minh |
| Đặt mục tiêu metrics thay cho chất lượng | Có thể làm đẹp số liệu nhưng mã khó hiểu hơn | Đánh giá cùng hành vi, test và review |
| Không ghi nhận nợ có chủ đích | Giải pháp tạm thời bị quên và trở thành mặc định | Ghi lý do, owner, rủi ro và ngày xem xét |
| Không kiểm tra sau khi trả nợ | Không biết chi phí hoặc rủi ro có giảm không | Xác định tiêu chí hoàn tất và đo lại cùng scope |

## 15. Checklist đánh giá và xử lý nợ kỹ thuật

- [ ] Vấn đề được mô tả bằng bằng chứng cụ thể, không chỉ bằng nhận xét chung.
- [ ] Đã phân biệt bug, vulnerability, code smell và technical debt.
- [ ] Nguyên nhân gốc được xác định hoặc có kế hoạch điều tra.
- [ ] Phần nợ gốc và chi phí phát sinh được ước lượng phù hợp.
- [ ] Tác động tới thay đổi, review, kiểm thử và vận hành được xem xét.
- [ ] Ưu tiên dựa trên rủi ro, tần suất thay đổi và phạm vi ảnh hưởng.
- [ ] Có owner và điều kiện hoàn tất rõ ràng.
- [ ] Refactor được chia nhỏ và có test bảo vệ hành vi.
- [ ] Quality Profile/Gate kiểm soát nợ mới theo phạm vi phù hợp.
- [ ] Sau khi xử lý, metrics và kết quả kiểm thử được đo lại trên cùng cơ sở.
- [ ] Backlog được xem lại định kỳ và các khoản nợ có chủ đích được đánh giá đúng hạn.

## Kết luận

Nợ kỹ thuật phát sinh từ những lựa chọn hoặc trạng thái kỹ thuật làm tăng chi phí thay đổi trong tương lai. Nguyên nhân có thể đến từ áp lực thời gian, thiết kế không phù hợp, thiếu kiểm thử, duplication, dependency lỗi thời hoặc thiếu hiểu biết nghiệp vụ. Khi trì hoãn xử lý, nhóm có thể phải trả thêm chi phí tìm hiểu, phối hợp, kiểm thử, sửa lỗi và vận hành.

Để quản lý nợ hiệu quả, cần dùng bằng chứng từ Continuous Inspection, lịch sử thay đổi và vận hành để xác định nguyên nhân, ước lượng phần nợ gốc và chi phí phát sinh, rồi ưu tiên theo tác động thực tế. Quality Profile và Quality Gate giúp ngăn nợ mới tích lũy; backlog, refactor từng bước và đo lại kết quả giúp giảm nợ cũ có chủ đích. Mục tiêu cuối cùng là làm cho thay đổi tiếp theo dễ hiểu, an toàn và ít tốn công hơn.

