# Thiết lập tiêu chí sẵn sàng phát hành cùng kỹ thuật và vận hành

> **Trọng tâm bài học:** Cùng kỹ thuật và vận hành chuyển rủi ro đối với người dùng thành tiêu chí sẵn sàng phát hành có phạm vi, bằng chứng và người xác nhận cụ thể. **Nguyên tắc cốt lõi:** Chỉ bật hoặc mở rộng trong phạm vi đã được chứng minh đủ điều kiện; một điều kiện chặn chưa biết không thể được bù bằng nhiều tiêu chí khác đã đạt.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt hoàn tất phát triển, triển khai, phát hành và ra mắt.
- Chuyển rủi ro sản phẩm thành tiêu chí có thể kiểm chứng cùng kỹ thuật và vận hành.
- Gắn mỗi tiêu chí với phạm vi, người chịu trách nhiệm, bằng chứng và quy tắc xử lý khi chưa đạt.
- Lập quyết định phát hành, hoãn hoặc thu hẹp phạm vi dựa trên bằng chứng.
- Thiết lập phát hành theo đợt, điều kiện dừng và cách khôi phục phù hợp với tác động lên người dùng.

## 1. Bối cảnh và phạm vi

Một nhóm đã hoàn tất tính năng, kiểm thử không còn lỗi nghiêm trọng và chiến dịch giới thiệu đã có lịch. Điều đó chưa đủ để biết sản phẩm có thể được phát hành an toàn hay không. Nếu không ai biết cách phát hiện dữ liệu sai, người trực không có quyền tắt tính năng hoặc bộ phận hỗ trợ chưa biết trả lời khách hàng, rủi ro chỉ bị chuyển từ giai đoạn phát triển sang người dùng.

Trong quản lý sản phẩm, tiêu chí sẵn sàng phát hành giúp cả nhóm trả lời một câu hỏi chung: **với phạm vi người dùng, phiên bản và điều kiện vận hành đã xác định, chúng ta có đủ bằng chứng để chấp nhận phần rủi ro còn lại không?** Product Manager (PM) phối hợp định nghĩa câu trả lời này, thay vì tự xác nhận thay cho kỹ thuật hoặc chỉ thu thập các dấu tích vào ngày phát hành.

Phạm vi bài học là phối hợp quyết định và quản trị rủi ro phát hành. Đây không phải hướng dẫn triển khai một hệ thống CI/CD hay một bộ ngưỡng kỹ thuật dùng chung cho mọi sản phẩm.

## 2. Thống nhất thế nào là “sẵn sàng”

### 2.1. Bốn mốc thường bị gộp làm một

| Mốc | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Hoàn tất phát triển | Phần việc có đáp ứng yêu cầu và quy ước chất lượng của nhóm không? | Luồng nhập dữ liệu đã được lập trình, rà soát và kiểm thử |
| Triển khai (deployment) | Phiên bản đã có mặt trong môi trường mục tiêu chưa? | Mã mới chạy trên môi trường sản xuất nhưng tính năng đang tắt |
| Phát hành (release) | Người dùng nào thực sự được sử dụng năng lực mới? | Chỉ năm tài khoản thử nghiệm thấy chức năng nhập dữ liệu |
| Ra mắt (launch) | Thị trường và khách hàng được giới thiệu sản phẩm như thế nào? | Công bố rộng rãi, hướng dẫn sử dụng, hoạt động bán hàng |

Một sản phẩm có thể triển khai trước, phát hành dần và ra mắt sau. Nhờ tách các mốc này, PM có thể giữ lịch truyền thông ở mức có điều kiện thay vì buộc mọi khách hàng phải tiếp xúc với một thay đổi chưa đủ bằng chứng.

“Definition of Done”, tức quy ước hoàn tất công việc, thường áp dụng cho một hạng mục hoặc một nhóm. Tiêu chí sẵn sàng phát hành xét thêm trạng thái **toàn hệ thống và hoạt động phục vụ người dùng**: phụ thuộc có tương thích không, dữ liệu có an toàn không, có thể phát hiện và xử lý sự cố không, ai sẽ chịu trách nhiệm sau khi bật tính năng?

### 2.2. Sẵn sàng luôn gắn với một phạm vi cụ thể

Không ghi “tính năng đã sẵn sàng” mà thiếu những thông tin sau:

- Phiên bản hoặc cấu hình nào được đánh giá?
- Bật cho nhóm khách hàng, thị trường, nền tảng và quyền sử dụng nào?
- Tải, giới hạn dữ liệu và khung thời gian vận hành nào nằm trong phạm vi?
- Có thay đổi dữ liệu hoặc tác động nào khó đảo ngược?
- Những phần nào chưa được phát hành?

Một bản phát hành phù hợp cho năm khách hàng được hỗ trợ sát có thể chưa phù hợp cho toàn bộ khách hàng tự phục vụ. Bằng chứng ở môi trường thử nghiệm cũng không tự chứng minh rằng cấu hình sản xuất đã đúng.

### 2.3. Ba nhóm điều kiện cần cùng tồn tại

1. **Giá trị và hành vi sản phẩm:** luồng quan trọng hoạt động đúng, người dùng hiểu kết quả, giới hạn được giải thích rõ.
2. **An toàn và khả năng phục hồi:** lỗi không gây tổn hại vượt mức chấp nhận; có cách hạn chế ảnh hưởng và xử lý dữ liệu đã thay đổi.
3. **Khả năng vận hành:** đo được điều đang xảy ra, cảnh báo đến đúng người, có người xử lý và hỗ trợ khách hàng.

Chỉ có nhóm thứ nhất dễ dẫn đến “demo tốt nhưng vận hành kém”. Chỉ có hai nhóm sau lại có thể tạo ra một tính năng chạy ổn nhưng không giải quyết được vấn đề người dùng.

## 3. Bắt đầu bằng rủi ro, không bắt đầu bằng một checklist dài

### 3.1. Vẽ luồng người dùng và các điểm có thể gây hại

PM cùng kỹ thuật, kiểm thử, vận hành và hỗ trợ chọn những luồng thực sự quan trọng. Với mỗi luồng, hỏi:

- Người dùng đang cố hoàn thành việc gì?
- Điều gì xảy ra nếu kết quả sai, chậm, lặp lại hoặc không xuất hiện?
- Ai bị ảnh hưởng và nhóm phát hiện bằng cách nào?
- Có sửa được sau đó không? Mất bao lâu và có cần khách hàng tham gia không?
- Có phụ thuộc bên ngoài hoặc thay đổi khác diễn ra đồng thời không?

Ví dụ, lỗi màu nút có thể gây khó chịu. Lỗi cho phép nhìn thấy dữ liệu của tài khoản khác là một loại rủi ro khác hẳn. Không nên dùng cùng một mức ưu tiên chỉ vì cả hai đều được ghi là “bug”.

### 3.2. Chọn mức kiểm soát theo thay đổi

| Đặc tính thay đổi | Điều nên kiểm chứng kỹ hơn |
|---|---|
| Chỉ đổi nội dung, dễ hoàn nguyên | Hiển thị đúng, liên kết đúng, nội dung không gây hiểu nhầm |
| Thay đổi luồng thao tác thường dùng | Hoàn thành tác vụ, khả năng tiếp cận, lỗi người dùng và hỗ trợ |
| Ghi hoặc chuyển đổi dữ liệu | Tính toàn vẹn, xử lý lặp, đối soát, kế hoạch khôi phục dữ liệu |
| Thay đổi quyền truy cập | Các vai trò được phép và không được phép, cách ly dữ liệu, dấu vết truy cập cần thiết |
| Phụ thuộc dịch vụ khác | Tương thích, hết thời gian chờ, suy giảm dịch vụ, người liên hệ khi có sự cố |
| Khó đảo ngược hoặc ảnh hưởng diện rộng | Phạm vi thử nghiệm nhỏ hơn, diễn tập, quyền dừng và quyết định rõ hơn |

Bảng này định hướng thảo luận chứ không thay thế đánh giá chuyên môn. Một thay đổi nhìn có vẻ nhỏ vẫn có thể ảnh hưởng dữ liệu hoặc quyền truy cập.

### 3.3. Xác định những điều không được phép xảy ra

Nhóm cần diễn đạt các bất biến quan trọng bằng ngôn ngữ người dùng. Ví dụ:

- Một thao tác thử lại không tạo hai đơn giống nhau.
- Tài khoản A không đọc hoặc sửa dữ liệu của tài khoản B.
- Khi giao diện báo nhập thành công, số bản ghi được tạo khớp với kết quả đối soát.
- Tắt tính năng không làm mất khả năng xem dữ liệu hợp lệ đã tạo trước đó.

Các điều kiện này không được bù trừ bằng điểm tốt ở nơi khác. “Đạt 95% checklist” không phải lý do để phát hành khi 5% còn lại chứa một lỗi có thể làm lộ dữ liệu.

## 4. Viết một tiêu chí có thể ra quyết định

### 4.1. Công thức thực hành

Một tiêu chí hữu ích gồm:

> Trong **phạm vi và điều kiện xác định**, **kết quả cần đạt** phải thỏa **ngưỡng hoặc quy tắc**, được xác minh bằng **bằng chứng**, do **người chịu trách nhiệm** xác nhận. Nếu không đạt hoặc chưa biết, áp dụng **hành động đã thống nhất**.

So sánh:

| Cách viết khó sử dụng | Cách viết có thể kiểm chứng |
|---|---|
| Hiệu năng tốt | Với tệp tối đa 2.000 dòng và ba công việc chạy đồng thời, p95 thời gian xử lý không quá 90 giây trong kịch bản tải đã thống nhất |
| Không có lỗi nghiêm trọng | Không còn lỗi mở thuộc mức chặn phát hành theo định nghĩa của bản phát hành; danh sách lỗi còn lại có tác động, người nhận trách nhiệm và phương án xử lý |
| Có thể rollback | Đã diễn tập tắt nhận công việc mới trong tối đa 10 phút; xử lý rõ công việc đang chạy và dữ liệu đã ghi. Nếu phương án có quay về mã cũ, đã kiểm chứng tương thích và đối soát sau thao tác; không gọi riêng việc tắt tính năng là đã kiểm chứng rollback |
| Vận hành đã biết | Người trực chính và dự phòng đã xác nhận ca trực, quyền truy cập và việc nhận cảnh báo thử |
| Tracking xong | Một lượt chạy kiểm chứng cho thấy số công việc được nhận, thành công và thất bại khớp giữa nguồn nghiệp vụ và bảng theo dõi trong độ trễ cho phép |

Các con số trên chỉ là ví dụ học tập. Nhóm phải chọn ngưỡng theo mức rủi ro, đường cơ sở hiện tại, kỳ vọng người dùng và khả năng đo, không sao chép chúng sang sản phẩm khác.

### 4.2. Chốt định nghĩa chỉ số trước khi xem kết quả

Với mỗi ngưỡng, ghi rõ:

- Sự kiện bắt đầu và kết thúc; đơn vị đo.
- Tử số, mẫu số và các trường hợp loại trừ.
- Khoảng thời gian, số mẫu tối thiểu và cách xử lý thiếu dữ liệu.
- Môi trường, phiên bản, dữ liệu thử và cấu hình tải.
- Nguồn chuẩn khi hai bảng số liệu khác nhau.
- Điều gì là dấu hiệu cần điều tra, điều gì bắt buộc dừng ngay.

Ví dụ, “tỷ lệ lỗi nhập dữ liệu” có thể trộn lỗi hệ thống với file sai định dạng do người dùng gửi. Nếu muốn đo độ tin cậy xử lý, có thể định nghĩa:

```text
Tỷ lệ thất bại kỹ thuật
= số công việc đã nhận nhưng kết thúc thất bại do hệ thống
  / tổng số công việc đã nhận và đã có kết quả cuối cùng
```

Các tệp bị từ chối ngay vì sai cấu trúc không nằm trong mẫu số này, nhưng vẫn cần một chỉ số riêng vì tỷ lệ từ chối cao có thể cho thấy trải nghiệm hoặc hướng dẫn kém. Công việc còn đang chạy phải được theo dõi bằng tuổi công việc và số lượng tồn, tránh làm đẹp tỷ lệ bằng cách bỏ quên những việc không bao giờ kết thúc.

p95 là phân vị thứ 95 của một tập quan sát, không phải thời gian tối đa. Một p95 tốt vẫn có thể che một số trường hợp rất chậm. Vì vậy, nếu người dùng không được chờ quá một mức nhất định, nhóm cần thêm cách phát hiện công việc bị treo hoặc thời gian chờ vượt giới hạn, không chỉ nhìn p95.

### 4.3. Phân biệt mức bắt buộc và phần rủi ro có thể chấp nhận

- **Điều kiện chặn:** phải đạt trước khi bật trong phạm vi đã định. Không có bằng chứng được xem là chưa đạt để ra quyết định, không phải mặc nhiên an toàn.
- **Điều kiện có thể chấp nhận ngoại lệ:** chỉ áp dụng cho tác động đã được giới hạn, có cách giảm thiểu, người có thẩm quyền chấp nhận và hạn xử lý.
- **Không áp dụng:** có lý do cụ thể được người phụ trách xác nhận. Không dùng nhãn này để tránh một phép kiểm khó thực hiện.

Ví dụ, thiếu ảnh minh họa trong một bài hướng dẫn có thể được chấp nhận khi đã có hướng dẫn chữ rõ ràng và người hỗ trợ sẵn sàng. Chưa kiểm tra cách ly dữ liệu giữa tài khoản không thể được xử lý bằng một ghi chú “sẽ bổ sung sau”.

Không để PM tự hạ cấp điều kiện chặn vào phút cuối chỉ để giữ lịch. Nếu muốn đổi phạm vi, nhóm phải đánh giá lại tác động và bằng chứng cho phạm vi mới.

## 5. Phân công giữa sản phẩm, kỹ thuật và vận hành

Tên chức danh có thể khác giữa các tổ chức. Điều quan trọng là mỗi đầu việc có người chịu trách nhiệm rõ và mỗi quyết định có người được quyền thực hiện.

| Vai trò | Trách nhiệm chính trong đánh giá sẵn sàng |
|---|---|
| PM | Làm rõ người dùng, giá trị, phạm vi phát hành, luồng quan trọng, tác động kinh doanh và thông điệp về giới hạn |
| Đại diện kỹ thuật | Xác nhận rủi ro thiết kế, phụ thuộc, tính tương thích, bằng chứng kiểm thử kỹ thuật và cách phục hồi |
| Kiểm thử hoặc người phụ trách chất lượng | Kiểm tra khả năng truy vết từ rủi ro đến ca kiểm thử, khoảng trống bao phủ và lỗi còn mở |
| Vận hành hoặc người trực dịch vụ | Xác nhận giám sát, cảnh báo, năng lực xử lý, tài liệu ứng phó, ca trực và quyền thao tác |
| Hỗ trợ khách hàng | Chuẩn bị hướng dẫn, nhận biết vấn đề, thông tin cần thu thập và đường chuyển cấp |
| Chuyên gia bảo mật, dữ liệu hoặc tuân thủ khi cần | Đánh giá phần rủi ro thuộc chuyên môn và điều kiện không được bỏ qua |
| Người quyết định phát hành được chỉ định | Ghi nhận quyết định, phạm vi được phép, ngoại lệ và người chịu trách nhiệm sau phát hành |

Trong nhóm nhỏ, một người có thể kiêm nhiều vai trò. Việc kiêm nhiệm không làm biến mất nghĩa vụ kiểm chứng. Nên có người rà soát độc lập cho các tác động khó đảo ngược khi nguồn lực cho phép.

Trước ngày phát hành, thống nhất thêm:

1. Ai điều phối quyết định bật hoặc mở rộng phạm vi?
2. Ai có quyền tạm dừng ngay khi chạm ngưỡng an toàn?
3. Ai chỉ huy khi có sự cố và ai thay thế khi người đó vắng mặt?
4. Ai quyết định phương án xử lý dữ liệu đã thay đổi?
5. Ai cập nhật cho khách hàng và các nhóm nội bộ?

Người trực không nên phải chờ họp đầy đủ mới được tạm dừng một thay đổi đã vi phạm điều kiện dừng được duyệt trước. Quyền này phải được thống nhất và cấp truy cập thực tế từ trước.

## 6. Sản phẩm mẫu: phát hành nhập đơn nháp từ CSV

### 6.1. Bối cảnh giả định

Các dữ kiện và con số dưới đây được tạo riêng cho bài học, không mô tả một sản phẩm đang vận hành.

Sản phẩm SaaS **KhoGọn** giúp doanh nghiệp quản lý đơn hàng. Nhóm bổ sung tính năng nhập hàng loạt **đơn nháp** từ CSV để giảm nhập tay.

Phạm vi đề xuất:

- 100 tài khoản doanh nghiệp đủ điều kiện sử dụng.
- Đợt đầu chỉ bật cho năm tài khoản thử nghiệm đã đồng ý tham gia.
- Mỗi tệp tối đa 2.000 dòng và 10 MB; chỉ vai trò được cấp quyền mới được nhập.
- Tệp phải qua kiểm tra trước khi nhận xử lý. Theo thiết kế của bản phát hành này, một tệp được chấp nhận phải tạo đầy đủ các đơn nháp hợp lệ hoặc không tạo đơn nào; người dùng nhận kết quả rõ ràng.
- Nhập đơn không gửi email, không thu tiền và không trừ tồn kho. Các hành động này nằm ngoài phạm vi.
- Có thể tắt nhận yêu cầu nhập mới theo từng tài khoản. Đơn nháp đã nhập hợp lệ vẫn xem được trong giao diện cũ.

Vấn đề người dùng cần giải quyết là giảm thao tác thủ công mà không làm họ phải dò và xóa đơn trùng. Vì vậy, tốc độ nhập không thể được ưu tiên hơn tính đúng và khả năng đối soát.

### 6.2. Ma trận sẵn sàng phát hành mẫu

Trong ma trận này, R1 đến R6 và phần chọn đúng tài khoản của R8 là điều kiện chặn. R7 có thể được cân nhắc ngoại lệ với phần thiếu mang tính trình bày, nhưng hướng dẫn về giới hạn và cách nhận trợ giúp vẫn phải có. Các ngưỡng phải được nhóm duyệt trước khi thu thập bằng chứng.

| Mã | Tiêu chí | Bằng chứng cần có | Người xác nhận |
|---|---|---|---|
| R1 | Các tình huống bắt buộc về nhập đủ hoặc không nhập, thử lại không trùng và đối soát số đơn đều đạt; không còn lỗi mức chặn | Kết quả các ca bắt buộc trên đúng bản ứng viên, bản đối soát dữ liệu, danh sách lỗi và tác động | Kỹ thuật và kiểm thử |
| R2 | Chỉ vai trò được phép có thể nhập; không truy cập chéo tài khoản; nhật ký không ghi nội dung CSV chứa dữ liệu khách hàng | Kết quả kiểm tra vai trò và cách ly; mẫu nhật ký đã kiểm tra; phạm vi dữ liệu được ghi và thời gian lưu đã được người phụ trách chấp thuận | Kỹ thuật và người phụ trách dữ liệu/bảo mật |
| R3 | Với tệp 2.000 dòng, ba công việc đồng thời, p95 xử lý không quá 90 giây; p95 luồng xem đơn tăng không quá 10% so với đường cơ sở ở cùng tải | Báo cáo tải có số mẫu đã thống nhất, cấu hình, dữ liệu, phiên bản và kết quả so sánh | Kỹ thuật |
| R4 | Tắt nhận công việc mới trong tối đa 10 phút; công việc đang chạy có trạng thái cuối rõ; đơn nháp đã tạo vẫn truy cập được | Biên bản diễn tập, mốc thời gian, kết quả kiểm tra sau khi tắt, người có quyền thực hiện | Kỹ thuật và vận hành |
| R5 | Đo được số việc nhận, thành công, thất bại, bị treo và thời gian xử lý; cảnh báo thử đến được người trực | Một kịch bản kiểm chứng từ thao tác đến bảng theo dõi và cảnh báo; độ trễ đo không quá năm phút trong ca kiểm chứng | Vận hành |
| R6 | Có người trực chính, dự phòng và tài liệu ứng phó dùng được trong toàn bộ thời gian theo dõi đợt đầu | Xác nhận ca trực, kiểm tra quyền, đường chuyển cấp và một lượt diễn tập xử lý | Vận hành |
| R7 | Người dùng và hỗ trợ biết giới hạn tệp, ý nghĩa kết quả, cách xử lý tệp bị từ chối và cách báo vấn đề | Hướng dẫn đã thử với tình huống mẫu; câu trả lời hỗ trợ; thông tin chuyển cấp không đòi gửi toàn bộ CSV nhạy cảm | PM và hỗ trợ |
| R8 | Cấu hình chỉ bật cho năm tài khoản đã chọn; có lịch đánh giá từng đợt, điều kiện dừng và thông điệp đúng phạm vi | Danh sách định danh tài khoản được rà soát, kiểm tra cờ bật/tắt, kế hoạch mở rộng được duyệt | PM và kỹ thuật |

Trong bài học này, **lỗi mức chặn** là lỗi có thể làm lộ dữ liệu, tạo mất hoặc trùng đơn, báo thành công sai, làm luồng nhập chính không dùng được mà không có cách thay thế chấp nhận được, hoặc làm mất khả năng phát hiện và hạn chế ảnh hưởng theo kế hoạch. Nhóm phải điều chỉnh định nghĩa theo sản phẩm thật; các nhãn P0, P1 giữa các công ty không mặc nhiên giống nhau.

Ma trận không ghi đơn giản “QA ký”, “Ops ký”. Người xác nhận phải nhìn được bằng chứng cụ thể. Cùng một người có thể ký nhiều dòng, nhưng một chữ ký chung không thay thế được các phép kiểm.

### 6.3. Kế hoạch phát hành theo đợt

Kế hoạch minh họa:

1. Bật cho năm tài khoản thử nghiệm.
2. Chỉ xem xét tăng lên 20 tài khoản sau ít nhất 48 giờ, có một ngày làm việc đầy đủ của nhóm khách hàng, ít nhất 100 công việc đã có kết quả cuối và toàn bộ điều kiện mở rộng đạt.
3. Lặp lại đánh giá ở phạm vi 20 tài khoản trước khi mở cho đủ 100 tài khoản. Kiểm tra lại năng lực và bằng chứng tải phù hợp với phạm vi mới, không mặc nhiên dùng kết quả của năm tài khoản.

Điều kiện mở rộng trong ví dụ gồm: không có sự kiện vi phạm bất biến; không có điều kiện dừng chưa được xử lý; không còn khoảng trống giám sát; các tiêu chí R1–R8 còn áp dụng cho phạm vi mới; người trực và hỗ trợ xác nhận đủ năng lực. Ngoài ra, nhóm phải xem phân bố thời gian xử lý thực tế, tỷ lệ thất bại và phản hồi về khả năng hoàn thành tác vụ, không chỉ đếm số tài khoản đã bật.

Nếu không đủ lưu lượng, giữ nguyên phạm vi để tiếp tục thu thập bằng chứng hoặc thống nhất một cách kiểm chứng bổ sung. Hết 48 giờ không tự tạo quyền mở rộng. Với sản phẩm có chu kỳ sử dụng theo tuần hoặc theo tháng, khoảng quan sát cần bao phủ chu kỳ liên quan thay vì sao chép mốc 48 giờ này.

Cần tránh suy luận rằng người dùng thử nghiệm đại diện hoàn toàn cho khách hàng phổ thông. Họ có thể được hỗ trợ nhiều hơn, dùng dữ liệu sạch hơn hoặc chấp nhận lỗi tốt hơn. Khi mở rộng, bổ sung nhóm có đặc điểm sử dụng khác mà vẫn nằm trong phạm vi an toàn đã duyệt.

### 6.4. Điều kiện dừng và quy tắc thiếu dữ liệu

Ví dụ về quy tắc đã thống nhất cho đợt thử nghiệm:

| Tín hiệu | Quy tắc hành động |
|---|---|
| Có một trường hợp xác nhận truy cập chéo tài khoản, mất dữ liệu hoặc tạo đơn trùng | Tạm dừng nhận công việc mới ngay trong phạm vi có thể bị ảnh hưởng; kích hoạt quy trình sự cố và xác định đầy đủ phạm vi |
| Tỷ lệ thất bại kỹ thuật lớn hơn 2% trong cửa sổ 30 phút, có ít nhất 50 công việc đã có kết quả cuối | Tạm dừng nhận công việc mới của đợt thử nghiệm; kiểm tra nguyên nhân trước khi bật lại |
| Không đủ 50 kết quả cuối trong cửa sổ theo dõi | Không kết luận an toàn từ tỷ lệ; kiểm tra từng lỗi, theo dõi công việc tồn và chưa dùng cửa sổ đó làm bằng chứng mở rộng |
| Không còn nhận được dữ liệu giám sát tin cậy quá năm phút | Tạm dừng nhận công việc mới vì không còn điều kiện quan sát đã cam kết |
| Có công việc chưa kết thúc sau năm phút | Cảnh báo để người trực kiểm tra; không coi công việc đó là thành công và không mở rộng khi chưa giải thích được tình trạng tồn |

Khi áp dụng tỷ lệ theo cửa sổ, dùng cùng một quy ước nhất quán, chẳng hạn các công việc có kết quả cuối trong 30 phút gần nhất, và ghi riêng tuổi của những công việc chưa kết thúc. Không trộn mẫu số theo thời điểm nhận với tử số theo thời điểm kết thúc mà không có cơ chế đối soát.

Ngưỡng dừng phục vụ bảo vệ người dùng, không phải một phép chứng minh thống kê rằng tính năng tốt hơn hoặc kém hơn phiên bản cũ. Số mẫu tối thiểu giúp tránh diễn giải tỷ lệ từ vài lượt dùng, nhưng không loại bỏ mọi bất định. Một sự kiện nghiêm trọng vẫn buộc dừng ngay dù mới có một lượt dùng.

Sau khi tạm dừng, người trực xử lý công việc đã được nhận theo phương án diễn tập. Không tự ý hủy giữa chừng nếu điều đó có thể tạo trạng thái dữ liệu không rõ ràng.

### 6.5. Đầu ra hoàn chỉnh: bản ghi quyết định và kết quả đợt đầu

Để đi từ ma trận dự kiến đến một quyết định dùng được, giả định nhóm đã thu thập các bằng chứng sau trên **rc8**, cấu hình **csv-pilot-v1**. Các mã bằng chứng dưới đây là định danh nội bộ của tình huống học tập, không phải đường dẫn tới tài liệu thật.

| Tiêu chí | Kết quả trên rc8 và bằng chứng đã xác nhận |
|---|---|
| R1 | Đạt 22/22 ca bắt buộc; đối soát khớp; không còn lỗi mức chặn. Kỹ thuật và kiểm thử xác nhận `KT-08` |
| R2 | Các ca vai trò/cách ly đều đạt, nhật ký không chứa nội dung CSV; phạm vi và thời gian lưu được duyệt. Kỹ thuật và phụ trách dữ liệu xác nhận `DL-08` |
| R3 | Kiểm tra lại trên rc8 với 200 công việc, tệp 2.000 dòng và ba việc đồng thời: p95 xử lý 84 giây; p95 xem đơn từ 400 lên 424 ms, tăng 6%. Kỹ thuật xác nhận cấu hình tải và kết quả `TAI-08` |
| R4 | Diễn tập tắt nhận việc mới trong tám phút; việc đang chạy kết thúc và đối soát đúng, đơn đã nhập vẫn xem được. Kỹ thuật và vận hành xác nhận `DUNG-08` |
| R5 | Số việc nhận và trạng thái khớp nguồn nghiệp vụ; có kiểm tra tuổi việc tồn; cảnh báo thử tới cả hai người trực; độ trễ đo ba phút. Vận hành xác nhận `GS-08` |
| R6 | Người trực chính Lan và dự phòng Huy đã xác nhận lịch 72 giờ từ khi bật, đủ quyền, đã dùng tài liệu ứng phó và diễn tập chuyển cấp. Vận hành xác nhận `TRUC-08` |
| R7 | Hướng dẫn chữ đã thử thành công với tình huống mẫu, đủ giới hạn và kênh hỗ trợ; còn thiếu ảnh minh họa. PM và hỗ trợ xác nhận `HD-08` |
| R8 | Cấu hình chỉ cho năm tài khoản P01–P05, kiểm tra cả tài khoản ngoài nhóm; kế hoạch theo đợt và điều kiện dừng đã thống nhất. PM và kỹ thuật xác nhận `PV-08` |

**Bản ghi quyết định tại T0, trước khi bật:**

- **Người quyết định:** Mai, người phụ trách phát hành được chỉ định; có xác nhận chuyên môn của kỹ thuật, kiểm thử, dữ liệu và vận hành như bảng trên. PM điều phối nhưng không ký thay các xác nhận này.
- **Kết quả:** Phát hành có điều kiện, chỉ cho P01–P05 trên rc8/csv-pilot-v1. Tối đa 2.000 dòng và 10 MB mỗi tệp, không vượt ba công việc xử lý đồng thời trong đợt này; giữ giới hạn điều phối đã được kỹ thuật xác nhận. Không cấp quyền tự mở cho 20 hoặc 100 tài khoản.
- **Cơ sở:** Các điều kiện chặn đều đạt trên cùng phiên bản/cấu hình. Ngoại lệ duy nhất là ảnh minh họa của R7, không phải hướng dẫn xử lý lỗi hay giới hạn an toàn.
- **Ngoại lệ R7:** Mai chấp nhận vì hướng dẫn chữ đã được thử và hỗ trợ có thể hướng dẫn trực tiếp; PM An bổ sung ảnh trước T0 + 24 giờ. Khi hết hạn mà chưa xong, Mai và hỗ trợ phải đánh giá lại ngoại lệ; không tự coi ngoại lệ có hiệu lực vô hạn và chưa mở rộng nếu chưa xử lý.
- **Theo dõi và quyền dừng:** Lan trực chính, Huy dự phòng; có quyền tắt nhận việc mới khi chạm điều kiện buộc dừng ở mục 6.4. Thiếu số mẫu thì giữ phạm vi; việc tồn quá năm phút kích hoạt kiểm tra chứ không tự động dừng chỉ vì cảnh báo đó. Đo tỷ lệ theo công việc có kết quả cuối trong 30 phút gần nhất, loại tệp bị từ chối trước khi nhận, theo dõi riêng việc tồn. Khi dừng, xử lý việc đang chạy theo `DUNG-08`, đối soát dữ liệu rồi mới xét bật lại.
- **Thông tin cần dùng:** Bản hướng dẫn `HD-08`, quy trình ứng phó và đường chuyển cấp đã diễn tập trong `TRUC-08` là tài liệu tham chiếu của nhóm. PM An điều phối thông báo cho năm tài khoản nếu có ảnh hưởng; chỉ dùng mã công việc và mô tả lỗi, không yêu cầu gửi toàn bộ CSV nhạy cảm.
- **Đánh giá lại:** Kiểm tra ngoại lệ tại T0 + 24 giờ; chỉ xét mở rộng sau ít nhất 48 giờ, một ngày làm việc đầy đủ, ít nhất 100 kết quả cuối và mọi điều kiện mở rộng đạt. Thay mã, cấu hình, phạm vi, giới hạn tải hay bố trí trực phải xác nhận lại phần bằng chứng liên quan.

**Đóng vòng sau đợt đầu:** Tại T0 + 48 giờ trong tình huống giả định, có 120 công việc kết thúc, một thất bại kỹ thuật, không vi phạm bất biến; mọi cửa sổ đủ mẫu đều không chạm ngưỡng dừng, không có khoảng trống đo và không còn việc tồn chưa giải thích. Ảnh đã được bổ sung đúng hạn. Tỷ lệ gộp 1/120 ≈ 0,83% chỉ mô tả cả đợt, không thay thế kiểm tra từng cửa sổ 30 phút.

Tuy vậy, báo cáo hiện có chỉ xác nhận năng lực ba công việc đồng thời; nhóm chưa xác nhận tải của 20 tài khoản. **Quyết định tiếp theo là giữ năm tài khoản**, giao kỹ thuật kiểm chứng tải tương ứng và vận hành xác nhận năng lực hỗ trợ trước khi đánh giá lại. Lịch trực 72 giờ chưa tự gia hạn: nếu cần theo dõi lâu hơn, phải bố trí và xác nhận ca tiếp nối trước khi hết ca đã duyệt. Khi hoàn tất toàn bộ đợt phát hành, chỉ kết thúc theo dõi tăng cường sau khi không còn sự cố mở, ngoại lệ đã đóng và người nhận vận hành thường xuyên xác nhận bàn giao.

### 6.6. Vì sao chọn thiết kế này?

1. **Tách điều kiện chặn và ngoại lệ có hạn:** Giữ được việc bảo vệ dữ liệu trong R1–R2, đồng thời tránh hoãn vô ích vì ảnh minh họa. Ngoại lệ có người chấp nhận, biện pháp bù và hạn nên không biến thành nợ chất lượng vô chủ.
2. **Gắn bằng chứng với đúng phiên bản và giới hạn:** Kết quả rc8 không tự chứng minh cho một cấu hình mới. Giữ trần ba việc đồng thời tránh dùng bằng chứng kiểm tra ở tải thấp để bảo đảm cho tải chưa được xác nhận.
3. **Tách quyền dừng khỏi quyền mở rộng:** Người trực được hạn chế tác động ngay theo quy tắc đã duyệt, còn mở rộng cần quyết định mới. Cách này tránh phải đợi họp khi có hại nhưng vẫn ngăn việc tự mở rộng vì hết thời gian quan sát.
4. **Quan sát cả hành vi và chất lượng số liệu:** Tuổi việc tồn, cảnh báo thử và đối soát chống kết luận an toàn từ một tỷ lệ đẹp nhưng thiếu dữ liệu. Biên thiếu 100 kết quả cuối hoặc đổi tải đều dẫn đến giữ phạm vi, không tự coi là đạt.

## 7. Tổ chức quy trình phối hợp từ sớm đến sau phát hành

Có thể đọc quy trình bằng sơ đồ quyết định sau. Nhánh ngoại lệ chỉ được xét sau khi điều kiện chặn đã đạt, không phải một lối đi vòng khi thiếu bằng chứng.

```mermaid
flowchart TD
    A["Chốt phạm vi và rủi ro người dùng"] --> B["Thống nhất tiêu chí, người xác nhận và bằng chứng"]
    B --> C["Thu thập bằng chứng đúng phiên bản và diễn tập"]
    C --> D{"Mọi điều kiện chặn đã đạt?"}
    D -- "Không hoặc chưa biết" --> E["Chưa phát hành: giao việc và kiểm chứng lại"]
    E --> C
    D -- "Có" --> F{"Còn ngoại lệ được phép?"}
    F -- "Có" --> G["Chỉ bật sau khi ngoại lệ có người duyệt, biện pháp bù và hạn"]
    F -- "Không" --> H["Bật trong phạm vi đã duyệt"]
    G --> H
    H --> I["Theo dõi chất lượng và công việc tồn"]
    I --> J{"Chạm điều kiện dừng?"}
    J -- "Có" --> K["Tạm dừng nhận việc mới và ứng phó"]
    K --> C
    J -- "Không" --> L{"Đủ bằng chứng cho đợt lớn hơn?"}
    L -- "Chưa" --> I
    L -- "Có" --> M["Đánh giá lại phạm vi và bằng chứng của đợt tiếp theo"]
    M --> B
```

Việc kết thúc theo dõi tăng cường và bàn giao vận hành thường xuyên là một quyết định riêng sau các đợt, không được suy ra chỉ từ nhánh “không chạm ngưỡng dừng”.

### Bước 1: Chốt phạm vi và rủi ro khi giải pháp còn có thể điều chỉnh

PM đưa vào buổi trao đổi: vấn đề người dùng, kết quả mong đợi, luồng quan trọng, khách hàng mục tiêu và giới hạn dự kiến. Kỹ thuật nêu các phụ thuộc và thay đổi khó đảo ngược. Vận hành nêu khả năng quan sát, xử lý và năng lực hỗ trợ hiện tại.

Đầu ra là danh sách rủi ro chính, phạm vi dự kiến và người điều phối. Nếu chỉ mời vận hành sau khi lập trình xong, nhóm có thể phát hiện quá muộn rằng không thể tắt riêng tính năng hoặc không đo được kết quả.

### Bước 2: Cùng viết tiêu chí và cách thu thập bằng chứng

Mỗi rủi ro đáng kể cần một hoặc nhiều tiêu chí. Loại bỏ các dòng không thay đổi quyết định. Bổ sung các rủi ro chưa có bằng chứng dự kiến.

Kiểm tra ngược: “Nếu dòng này thất bại, chúng ta sẽ làm gì?” Nếu không ai trả lời được, tiêu chí có thể chưa rõ hoặc chưa đáng đưa vào cổng phát hành.

### Bước 3: Thu thập bằng chứng trong quá trình phát triển

Không chờ cuộc họp cuối mới tìm kết quả kiểm thử. Ghi rõ phiên bản, cấu hình và thời điểm của từng bằng chứng. Khi có thay đổi liên quan, người phụ trách xác định bằng chứng nào cần thực hiện lại.

Ví dụ, sửa cơ chế xử lý công việc có thể làm kết quả thử tải hoặc diễn tập tắt tính năng cũ không còn đủ giá trị. Không phải thay đổi nào cũng buộc kiểm tra lại tất cả, nhưng quyết định tái sử dụng bằng chứng cần có lý do và người chịu trách nhiệm.

### Bước 4: Diễn tập tình huống xấu

Chọn một số kịch bản có khả năng làm kế hoạch thất bại: công việc treo, dữ liệu giám sát ngừng cập nhật, người trực chính không phản hồi, cần tắt tính năng khi đang có việc chạy.

Diễn tập để tìm khoảng trống: người dự phòng có quyền không, cảnh báo có tới đúng nơi không, tài liệu có đủ cụ thể không, có đối soát được dữ liệu sau xử lý không? “Đã có tài liệu” nhưng chưa ai dùng thử vẫn là bằng chứng yếu.

### Bước 5: Ra quyết định bằng một bản ghi ngắn

Người điều phối tổng hợp trạng thái, không đọc lại toàn bộ checklist trong cuộc họp. Tập trung vào những điểm chưa đạt, chưa biết, thay đổi gần nhất và rủi ro còn lại.

Có ba kết quả rõ ràng:

- **Phát hành:** tất cả điều kiện chặn của phạm vi được phép đều đạt; khả năng theo dõi và dừng đã sẵn sàng.
- **Phát hành có điều kiện:** điều kiện chặn vẫn phải đạt; chỉ còn ngoại lệ được phép với rủi ro giới hạn, có người chấp nhận, biện pháp bù và hạn xử lý. Phạm vi, giới hạn phải ghi cụ thể.
- **Chưa phát hành:** có điều kiện chặn thất bại hoặc chưa có bằng chứng; nêu việc cần hoàn tất và thời điểm đánh giá lại.

Nếu điều kiện cần hoàn thành trước khi bật tính năng còn chưa xong, chưa được coi là đã có quyền bật. Có thể ghi “dự kiến phát hành sau khi X được xác nhận”, nhưng phải kiểm chứng X trước thao tác thực tế.

### Bước 6: Đánh giá sau mỗi đợt và đóng vòng học hỏi

Sau khi bật, đối chiếu kết quả thực tế với giả định: người dùng có hoàn thành tác vụ không, thất bại nằm ở hệ thống hay ở cách chuẩn bị dữ liệu, hỗ trợ có bị quá tải không?

Chỉ mở rộng khi bằng chứng cho phép. Ghi lại điều đã học để điều chỉnh tiêu chí cho các đợt sau. Khi đã đủ điều kiện kết thúc theo dõi tăng cường, bàn giao về nhịp vận hành thường xuyên và xác nhận người nhận trách nhiệm.

## 8. Phân biệt dừng phát hành, rollback và khôi phục dữ liệu

Một kế hoạch “có lỗi thì rollback” quá chung để bảo vệ người dùng.

- **Dừng mở rộng:** giữ nguyên nhóm đang dùng, không thêm nhóm mới. Phù hợp khi cần thêm bằng chứng nhưng chưa vi phạm điều kiện buộc tắt.
- **Tắt tính năng hoặc ngừng nhận yêu cầu mới:** giảm tác động tiếp diễn. Vẫn phải xử lý công việc đã nhận và những người đang thao tác.
- **Quay về phiên bản trước:** chỉ khả thi khi phiên bản cũ còn tương thích với dữ liệu và phụ thuộc hiện tại. Cần biết ai thực hiện và cách xác minh sau thao tác.
- **Sửa tiến (forward fix):** sửa bằng một phiên bản mới khi quay lui không an toàn hoặc không đủ tác dụng. Vẫn cần giới hạn tác động trong lúc chờ.
- **Khôi phục hoặc sửa dữ liệu:** xử lý hậu quả đã xảy ra. Đây là luồng riêng, không tự hoàn thành khi mã cũ được đưa trở lại.

Trong ví dụ KhoGọn, tắt chức năng nhập không xóa những đơn đã tạo. Nếu đã sinh đơn trùng, nhóm cần xác định công việc và đơn bị ảnh hưởng, bảo toàn dấu vết, kiểm tra các thao tác tiếp theo của khách hàng rồi chọn phương án xử lý được người có thẩm quyền duyệt. Không xóa hàng loạt hoặc khôi phục toàn bộ bản sao lưu chỉ vì thao tác đó nhanh: có thể làm mất những thay đổi hợp lệ của khách hàng khác.

PM cần hiểu tác động để thống nhất thông điệp và phạm vi, còn phương án kỹ thuật phải do người có chuyên môn xác nhận. Việc thay đổi lược đồ dữ liệu, dữ liệu đã gửi ra hệ thống khác hoặc hành động không thể thu hồi làm yêu cầu kiểm chứng trước phát hành quan trọng hơn.

## 9. Mẫu tài liệu phối hợp tối thiểu

Có thể dùng một trang chung, liên kết đến bằng chứng ở nơi chúng được tạo. Không cần sao chép dữ liệu khách hàng vào tài liệu phát hành.

```text
BẢN GHI SẴN SÀNG PHÁT HÀNH

Tên thay đổi:
Vấn đề người dùng và kết quả mong đợi:
Phiên bản/cấu hình được xét:
Phạm vi được phép: tài khoản, vai trò, nền tảng, giới hạn tải/dữ liệu
Ngoài phạm vi:
Thời điểm và người điều phối đánh giá:

Tiêu chí:
- Mã và rủi ro được kiểm soát:
- Loại: chặn / được phép ngoại lệ
- Điều kiện thử và ngưỡng:
- Bằng chứng, phiên bản, thời điểm:
- Người xác nhận:
- Trạng thái: đạt / không đạt / chưa biết / không áp dụng kèm lý do
- Việc còn thiếu, người làm và hạn đánh giá lại:

Quyết định: phát hành / phát hành có điều kiện / chưa phát hành
Phạm vi quyết định này cho phép:
Người ra quyết định và xác nhận chuyên môn cần thiết:
Rủi ro còn lại và ngoại lệ được chấp nhận:
Biện pháp bù, người chịu trách nhiệm, hạn xử lý/hết hiệu lực:

Kế hoạch theo đợt và điều kiện mở rộng:
Chỉ số, mẫu số, cửa sổ, số mẫu tối thiểu:
Điều kiện dừng và hành động tương ứng:
Người trực chính, dự phòng, quyền thực hiện:
Tài liệu ứng phó và đường chuyển cấp:
Cách xử lý công việc đang chạy và dữ liệu đã ghi:
Kế hoạch thông báo nội bộ/khách hàng:
Thời điểm rà soát tiếp theo và điều kiện kết thúc theo dõi tăng cường:
```

Bản ghi là trạng thái tại một thời điểm. Thay đổi phiên bản, cấu hình, phạm vi khách hàng, phụ thuộc hoặc ca trực có thể làm quyết định hết giá trị. Ghi rõ loại thay đổi nào cần xác nhận lại để tránh dùng một lần phê duyệt cũ cho một phạm vi mới.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ lập checklist vào ngày phát hành | Không còn thời gian thiết kế khả năng đo, tắt hoặc khôi phục | Đưa rủi ro và tiêu chí vào khi chốt giải pháp |
| Dùng một bộ tiêu chí như nhau cho mọi thay đổi | Việc nhỏ bị quá tải thủ tục, việc lớn thiếu kiểm soát | Điều chỉnh theo tác động, khả năng đảo ngược và phạm vi ảnh hưởng |
| Đếm số ô đã tích | Một điều kiện an toàn thất bại bị che bởi nhiều mục ít quan trọng đã đạt | Tách điều kiện chặn khỏi phần có thể ngoại lệ; chỉ bật khi mọi điều kiện chặn đạt |
| Nhầm không có báo cáo lỗi với không có lỗi | Kênh đo hoặc cảnh báo có thể chưa hoạt động | Kiểm chứng từ một thao tác thử đến dữ liệu theo dõi và cảnh báo trước khi bật |
| Dùng kết quả kiểm thử cũ mà không xét thay đổi | Bằng chứng không còn áp dụng cho bản thực tế | Gắn bằng chứng với phiên bản, cấu hình và đánh giá tác động để chọn phần phải kiểm tra lại |
| Chỉ nhìn tỷ lệ, bỏ qua mẫu số và việc đang treo | Tỷ lệ đẹp nhưng không đại diện hoặc bỏ sót thất bại | Công khai mẫu số, số mẫu, tuổi việc tồn và quy tắc thiếu dữ liệu |
| Ghi “có rollback” mà không diễn tập | Người trực có thể thiếu quyền hoặc quay lui không tương thích dữ liệu | Diễn tập và tách rõ phục hồi mã, cấu hình, công việc và dữ liệu |
| Ngoại lệ không có người nhận trách nhiệm | Nợ chất lượng kéo dài sau khi áp lực lịch đã qua | Ghi người chấp nhận, biện pháp bù, hạn và cách kiểm tra hoàn tất |
| Đạt thử nghiệm nhỏ là mở toàn bộ ngay | Không biết hệ thống và hỗ trợ chịu được phạm vi mới không | Có cổng đánh giá riêng trước mỗi bước mở rộng; kiểm tra tải, bằng chứng và ca trực cho phạm vi mới |

## Bài thực hành

Các bài dưới đây là những tình huống độc lập, dữ liệu đều giả định. Không cộng mẫu giữa các bài để đạt điều kiện mở rộng.

### Bài 1. Chuyển yêu cầu mơ hồ thành hai tiêu chí

Nhóm xuất báo cáo CSV có hai dòng dự thảo: “xuất nhanh” và “vận hành sẵn sàng”. Phạm vi thử là ba tài khoản trên **rc3/pilot-x**, tối đa 1.000 dòng/tệp và hai việc đồng thời. Nhóm đã chốt p95 không quá 45 giây trên ít nhất 100 công việc ở tải này. Người trực chính Lan và dự phòng Huy phải có quyền, nhận được cảnh báo thử trong hai phút, diễn tập tắt nhận việc mới trong tối đa năm phút. Kỹ thuật xác nhận hiệu năng, vận hành xác nhận mức sẵn sàng trực; cả hai tiêu chí là điều kiện chặn.

**Đầu ra:** Viết đúng hai tiêu chí dạng bảng gồm phạm vi, ngưỡng, bằng chứng cần lưu, người xác nhận và hành động khi không đạt hoặc chưa biết. Không tự thêm ngưỡng từ sản phẩm khác.

### Bài 2. Bạn có đồng ý bật tính năng không?

KhoGọn dự kiến bật bản ứng viên rc7 cho năm tài khoản. Theo ma trận đã thống nhất, nhóm có thông tin sau:

- R1 đạt đủ 22 ca bắt buộc trên rc7; không có lỗi mức chặn đang mở.
- R2 đã được xác nhận đạt trên rc7.
- Báo cáo R3 đạt trên rc6. rc7 thay đổi cơ chế xếp lịch công việc; chưa có đánh giá xem báo cáo cũ còn áp dụng hay không.
- R4 đã diễn tập trên rc7, tắt nhận việc mới sau tám phút; kết quả đối soát đạt.
- R5 có bảng theo dõi, nhưng chưa gửi cảnh báo thử đến người trực.
- R6 có người trực chính; người dự phòng được ghi tên nhưng chưa xác nhận ca trực và quyền truy cập.
- R7 đã có hướng dẫn chữ đầy đủ, chỉ thiếu ảnh minh họa. Bộ phận hỗ trợ đã thử dùng hướng dẫn với tình huống mẫu.
- R8 đã kiểm tra đúng năm tài khoản, có quy tắc theo dõi và dừng như trong ví dụ.

**Đầu ra:** Một bản quyết định ngắn kèm danh sách việc cần hoàn tất, trả lời bốn điểm:

1. Trạng thái của R3, R5 và R6 là gì? Thông tin nào còn thiếu?
2. Có thể gọi quyết định hiện tại là “phát hành có điều kiện” rồi bật ngay không?
3. Cần ai hoàn tất từng khoảng trống? Có thể thay đổi phạm vi nào mà vẫn phải đánh giá lại bằng chứng?
4. Phần thiếu ảnh minh họa cần được ghi nhận thế nào nếu nhóm chấp nhận ngoại lệ?

### Bài 3. Tính đúng chỉ số và chọn hành động

Trong một đợt thử nghiệm độc lập của KhoGọn, mọi điều kiện chặn đã được xác nhận trước khi bật. Dùng quy tắc dừng ở mục 6.4. Trong một cửa sổ 30 phút:

- 80 công việc đã được nhận và đã có kết quả cuối: 78 thành công, hai thất bại kỹ thuật.
- 20 tệp khác bị từ chối do sai cấu trúc ngay trước khi hệ thống nhận công việc.
- Không có công việc đang chạy hoặc bị treo trong cửa sổ này.
- Chưa ghi nhận sự kiện mất dữ liệu, đơn trùng hoặc truy cập chéo tài khoản.

**Đầu ra:** Tính tỷ lệ thất bại kỹ thuật theo định nghĩa đã chọn; kết luận quy tắc dừng có được kích hoạt không; tách hành động tức thời khỏi việc điều tra tiếp theo. Nêu vì sao chưa thể mặc định phải quay về mã cũ hoặc sửa dữ liệu.

### Bài 4. Xử lý thiếu quan sát và thiết kế cổng bật lại

Sản phẩm **NhắcViệc** đang thử gửi email nhắc hạn cho ba trong 40 tài khoản đủ điều kiện, bản rc2. Quy tắc được duyệt: mất dữ liệu giám sát tin cậy quá năm phút phải tạm dừng nhận lượt gửi mới; tỷ lệ thất bại kỹ thuật trên 2% trong 30 phút với ít nhất 50 lượt có kết quả cuối cũng buộc dừng; bất kỳ trường hợp xác nhận gửi nội dung sang sai tài khoản đều buộc dừng và kích hoạt ứng phó. Lượt chờ quá năm phút cần cảnh báo kiểm tra, không tự hủy. Bật lại cần giám sát hoạt động, người trực chính/dự phòng đủ quyền và quyết định xác nhận lại; mở rộng cần tối thiểu 100 kết quả cuối, 48 giờ quan sát và năng lực tải đã được xác nhận.

Sau 12 giờ, bản đối soát gần nhất có 18 lượt kết thúc đúng, không lỗi, bảy lượt đang chờ, lượt lâu nhất bảy phút. Kênh giám sát đã không tin cậy sáu phút; quyền thao tác của người dự phòng vừa hết hạn. PM đang muốn tăng lên 10 tài khoản ngày mai.

**Đầu ra:** Lập bảng gồm quyết định hiện tại, hành động/người chịu trách nhiệm, bằng chứng để bật lại và điều kiện còn thiếu để mở rộng. Thêm một nhánh ngoại lệ: nếu hỗ trợ xác nhận một email đã gửi nội dung sang sai tài khoản thì thay đổi cách ứng phó thế nào? Không yêu cầu khách hàng gửi toàn bộ nội dung email để chứng minh.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.** Hai dòng có thể viết như sau:

| Tiêu chí | Phạm vi và điều kiện đạt | Bằng chứng và người xác nhận | Khi không đạt / chưa biết |
|---|---|---|---|
| Hiệu năng xuất báo cáo | rc3/pilot-x, ba tài khoản; tệp tối đa 1.000 dòng, hai việc đồng thời; p95 ≤ 45 giây trên ít nhất 100 công việc | Báo cáo tải ghi phiên bản, cấu hình, số mẫu, dữ liệu, thời gian đo và kết quả p95; kỹ thuật xác nhận | Chưa phát hành; kỹ thuật xử lý hoặc bổ sung kiểm chứng rồi đánh giá lại |
| Khả năng trực và dừng | Cùng phạm vi; Lan/Huy có quyền, cảnh báo thử tới người trực trong hai phút; tắt nhận việc mới trong năm phút | Xác nhận ca trực/quyền, biên bản cảnh báo thử và diễn tập có mốc thời gian; vận hành xác nhận | Chưa bật; vận hành lấp khoảng trống, kiểm tra lại chuỗi cảnh báo và thao tác dừng |

Hai tiêu chí thay lời khẳng định mơ hồ bằng điều kiện có thể bác bỏ. Đủ chữ ký nhưng thiếu báo cáo đúng rc3 hoặc chưa thử cảnh báo vẫn không đạt điều kiện chặn.

**Bài 2.** R3 chưa biết vì chưa xác định được bằng chứng trên rc6 có đủ cho thay đổi ở rc7 hay không. Đại diện kỹ thuật cần đánh giá tác động và thực hiện lại phần kiểm chứng cần thiết. R5 chưa đạt đủ bằng chứng: người phụ trách vận hành cần kiểm tra cảnh báo từ đầu đến cuối. R6 cũng chưa sẵn sàng: người dự phòng phải xác nhận lịch, quyền và khả năng thực hiện nhiệm vụ, hoặc nhóm bố trí người thay thế phù hợp.

Đây đều là điều kiện chặn nên quyết định hiện tại là **chưa phát hành**. Không được đổi tên thành “có điều kiện” để bật trước rồi bổ sung sau. Có thể giữ mã đã triển khai nhưng tính năng vẫn tắt, tiếp tục kiểm chứng. Thu hẹp số tài khoản không tự loại bỏ nhu cầu có cảnh báo hay người xử lý sự cố.

Phần thiếu ảnh có thể là ngoại lệ giới hạn nếu người có thẩm quyền đồng ý rằng hướng dẫn chữ đủ dùng. Bản ghi cần nêu phần thiếu, lý do chấp nhận, người bổ sung và hạn xử lý; không ghi chung “tài liệu chưa xong”.

Nếu đề xuất giảm số tài khoản hoặc thay tải/cấu hình, PM phải chốt lại phạm vi và kỹ thuật/vận hành xác định bằng chứng liên quan cần làm lại. Không dùng thay đổi phạm vi như cách bỏ qua R5 hay R6.

**Bài 3.** Tỷ lệ thất bại kỹ thuật là 2 / 80 = 2,5%. Không dùng mẫu số 100 vì 20 tệp bị từ chối trước khi nhận công việc nằm ngoài định nghĩa này. Cửa sổ có ít nhất 50 kết quả cuối và tỷ lệ lớn hơn 2%, nên phải **tạm dừng nhận công việc mới của đợt thử nghiệm**, không chỉ dừng tăng số tài khoản.

Sau đó, người trực kiểm tra nguyên nhân, phạm vi bị ảnh hưởng và trạng thái dữ liệu; PM phối hợp hỗ trợ nếu người dùng cần được cập nhật. Chưa thể tự kết luận phải quay về mã cũ hoặc phải sửa dữ liệu vì đề bài chưa cho biết nguyên nhân và hậu quả của hai lỗi. Chỉ bật lại khi đã xử lý nguyên nhân hoặc có phương án được đánh giá lại, xác nhận các điều kiện liên quan và có quyết định mới.

**Bài 4.** Một bảng quyết định phù hợp:

| Quyết định / khoảng trống | Hành động và người chịu trách nhiệm | Bằng chứng cần cho bước tiếp theo |
|---|---|---|
| Tạm dừng nhận lượt gửi mới ngay | Người trực chính thực hiện quyền dừng đã được duyệt, không chờ họp | Ghi nhận đã dừng, phạm vi tài khoản, trạng thái hàng chờ; mất quan sát sáu phút đã vượt năm phút |
| Không kết luận an toàn từ 0/18 | Vận hành đối soát lại trạng thái trong khoảng mù; kỹ thuật kiểm tra bảy lượt chờ | Nguồn nghiệp vụ tin cậy và tuổi từng lượt; 18 kết quả ít hơn 50 nên chưa dùng cửa sổ này để kết luận theo tỷ lệ |
| Khôi phục điều kiện bật lại | Vận hành sửa giám sát, thử cảnh báo; khôi phục quyền cho dự phòng hoặc bố trí người thay thế đã xác nhận | Dữ liệu khớp đối soát, cảnh báo tới đúng người, quyền đã thử, tình trạng hàng chờ được giải thích; người có thẩm quyền xác nhận lại trước khi bật |
| Chưa mở rộng lên 10 tài khoản | PM điều chỉnh kế hoạch; kỹ thuật xác nhận tải dự kiến, vận hành xác nhận ca trực | Còn thiếu 48 giờ quan sát, 100 kết quả cuối và bằng chứng tải của phạm vi mới; bật lại ba tài khoản không tự cấp quyền mở rộng |

Lượt chờ bảy phút kích hoạt kiểm tra, không cho phép tự xóa hoặc gửi lại hàng loạt vì có thể tạo email trùng. Nếu xác nhận gửi sai tài khoản, phải kích hoạt quy trình sự cố, khoanh vùng và hạn chế tiếp tục lộ dữ liệu ngay, bảo toàn dấu vết tối thiểu; phối hợp phụ trách dữ liệu/bảo mật để đánh giá tác động và việc thông báo phù hợp. Không đợi đủ 50 lượt mới ứng phó: một sự kiện vi phạm bất biến đã đủ. Chỉ khôi phục mã hay giám sát không thu hồi email đã gửi, nên phải xử lý hậu quả riêng.

</details>

## Câu hỏi tự kiểm tra

1. Một hạng mục đạt Definition of Done có đồng nghĩa đã sẵn sàng phát hành cho mọi khách hàng không? Vì sao?
2. Tại sao “đạt 95% checklist” không phải là tiêu chuẩn quyết định phát hành?
3. “Chưa biết” và “không áp dụng” khác nhau thế nào khi đánh giá một điều kiện chặn?
4. Nếu p95 xử lý đạt ngưỡng, có thể kết luận không có công việc bị treo không?
5. Vì sao dừng nhận yêu cầu mới không tương đương với khôi phục dữ liệu hay quay về mã cũ?
6. Sau khi hoàn tất các đợt phát hành, cần xác nhận gì trước khi kết thúc theo dõi tăng cường?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. **Không.** Definition of Done đánh giá quy ước hoàn tất hạng mục; phát hành còn cần bằng chứng cho phiên bản, cấu hình, phạm vi, giám sát, trực và khả năng phục hồi của toàn dịch vụ.
2. **Các tiêu chí không bù trừ cho nhau.** Một điều kiện chặn về lộ dữ liệu còn thất bại vẫn ngăn bật, dù mọi mục trình bày khác đã hoàn tất. Quyết định phải dựa trên mức rủi ro và bằng chứng, không tỷ lệ ô tích.
3. **Chưa biết là thiếu căn cứ; không áp dụng là có căn cứ loại trừ.** Điều kiện chặn chưa biết phải ngăn bật; không áp dụng cần lý do đúng phạm vi và người chuyên môn xác nhận, không phải cách né một phép kiểm khó.
4. **Không.** p95 mô tả phân bố của tập được đo, không phải giá trị tối đa; việc chưa kết thúc còn có thể không vào tập này. Cần theo dõi riêng tuổi việc và số việc tồn để không bỏ sót sự cố.
5. **Mỗi hành động xử lý một lớp khác nhau.** Dừng nhận mới hạn chế tác động tiếp diễn; việc đang chạy và dữ liệu đã ghi vẫn tồn tại. Quay về mã cũ chỉ an toàn khi còn tương thích, còn sửa dữ liệu cần đối soát và phương án riêng.
6. **Xác nhận điều kiện bàn giao và người nhận.** Đối soát kết quả, đóng sự cố và ngoại lệ, bảo đảm giám sát/cảnh báo thường xuyên tiếp tục hoạt động, có người nhận trách nhiệm và tài liệu cập nhật. Không chỉ chờ hết một khoảng thời gian rồi ngừng trực tăng cường.

</details>

## Checklist nghiệm thu

- [ ] Ghi đúng phiên bản, cấu hình, nhóm tài khoản, vai trò và giới hạn tải/dữ liệu được phép bật.
- [ ] Đối chiếu luồng người dùng quan trọng với các rủi ro mất dữ liệu, sai quyền, lặp và báo thành công sai.
- [ ] Mỗi tiêu chí có ngưỡng hoặc quy tắc, bằng chứng truy vết được và người xác nhận chuyên môn.
- [ ] Tất cả điều kiện chặn đạt; mục chưa biết không được đánh dấu đạt, mục không áp dụng có lý do đã xác nhận.
- [ ] Bằng chứng còn áp dụng cho phiên bản/cấu hình hiện tại; mọi thay đổi liên quan đã được đánh giá để kiểm tra lại.
- [ ] Mỗi ngoại lệ được phép có người chấp nhận, phạm vi tác động, biện pháp bù, người xử lý và hạn hết hiệu lực.
- [ ] Định nghĩa chỉ số chốt tử số, mẫu số, cửa sổ, số mẫu tối thiểu, loại trừ và cách theo dõi việc chưa kết thúc.
- [ ] Đã thử chuỗi giám sát/cảnh báo, quy tắc mất quan sát và quyền dừng đến tận người trực chính/dự phòng.
- [ ] Đã diễn tập tắt nhận mới, xử lý việc đang chạy, kiểm tra tương thích khi quay lui và đối soát dữ liệu sau xử lý.
- [ ] Người dùng/hỗ trợ có hướng dẫn giới hạn, kết quả, cách nhận trợ giúp và đường chuyển cấp không đòi chia sẻ dữ liệu nhạy cảm dư thừa.
- [ ] Mỗi đợt có điều kiện mở rộng và dừng riêng; thiếu lưu lượng hoặc hết thời gian không tự cho phép mở rộng.
- [ ] Bản ghi có người quyết định, thời điểm đánh giá lại, ca trực đủ thời hạn và điều kiện bàn giao về vận hành thường xuyên.

## 10. Điểm cần nhớ

Tiêu chí sẵn sàng phát hành là một thỏa thuận có thể kiểm chứng giữa sản phẩm, kỹ thuật và vận hành. Thỏa thuận tốt nói rõ phạm vi nào được phép, bằng chứng nào đủ, rủi ro nào không được bỏ qua và ai hành động khi tình hình thay đổi.

PM đóng góp bằng cách nối chất lượng với hậu quả thật đối với người dùng và giá trị sản phẩm. Kỹ thuật xác nhận tính đúng, giới hạn và khả năng phục hồi. Vận hành xác nhận nhóm có thể quan sát, xử lý và duy trì dịch vụ. Một bản phát hành chỉ thực sự sẵn sàng khi ba góc nhìn này khớp với cùng một phiên bản và cùng một phạm vi.

Quyết định phát hành không kết thúc tại nút bật tính năng. Nó tiếp tục qua quan sát, dừng khi cần, xử lý hậu quả và dùng bằng chứng mới để quyết định bước tiếp theo.

## Tài liệu tham khảo

- [Google SRE Book — Reliable Product Launches at Scale](https://sre.google/sre-book/reliable-product-launches/): Tra cứu cách phối hợp liên nhóm, điều chỉnh quy trình theo thay đổi và duy trì checklist phát hành hữu ích thay vì tích ô hình thức.
- [Google SRE Book — Appendix E: Launch Coordination Checklist](https://sre.google/sre-book/launch-checklist/): Tra cứu các nhóm câu hỏi về tải, khả năng phục hồi, giám sát, bảo mật và kế hoạch theo đợt. Đây là checklist lịch sử, dùng để chọn chủ đề rà soát chứ không sao chép mọi hạng mục hay xem là tiêu chuẩn bắt buộc hiện hành.
- [Microsoft Azure Well-Architected Framework — Safe deployment practices](https://learn.microsoft.com/en-us/azure/well-architected/operational-excellence/safe-deployments): Tra cứu phát hành tăng dần, cổng kiểm tra sức khỏe, thời gian quan sát và khác biệt giữa khôi phục mã với thay đổi dữ liệu. Các ngưỡng và sản phẩm giả định trong bài là thiết kế phục vụ học tập, không phải ngưỡng do Microsoft hay Google quy định.
