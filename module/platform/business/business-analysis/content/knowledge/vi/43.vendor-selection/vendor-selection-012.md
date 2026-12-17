# Thực hành bảo vệ đề xuất chọn nhà cung cấp và chuyển cam kết thành ca nghiệm thu

Một đề xuất lựa chọn tốt phải trả lời được hai câu hỏi khác nhau: **vì sao nên chọn bên này theo tiêu chí đã công bố** và **làm sao chứng minh bên được chọn đã giao đúng điều họ cam kết**. Điểm tổng giúp so sánh hồ sơ đủ điều kiện; nó không thay thế bằng chứng đáp ứng yêu cầu bắt buộc. Một lời hứa trong hồ sơ cũng chưa tự trở thành điều kiện nghiệm thu có thể kiểm tra.

Bài này đặt BA vào một đợt mua CRM giả lập của doanh nghiệp tư nhân. BA chuẩn bị yêu cầu, bằng chứng và khuyến nghị; mua hàng quản lý chào giá và hợp đồng; hội đồng chốt lựa chọn. Ba hồ sơ dưới đây độc lập với hai phương án CRM trong bài Fit-Gap chương 25. Không chuyển chi phí, điểm hoặc kết luận của bài đó sang bài này.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

- Trình bày một khuyến nghị ngắn, truy được từ tiêu chí đến dữ liệu và bằng chứng.
- Bảo vệ nguyên tắc loại hồ sơ chưa chứng minh đủ điều kiện trước khi xếp hạng.
- Phân biệt kết quả theo trọng số chính thức với kịch bản phân tích độ nhạy.
- Chuyển cam kết chung thành điều kiện nghiệm thu có dữ liệu, vai trò, phép đo và người xác nhận.
- Giữ ranh giới giữa người phân tích, người quản lý thương mại và người quyết định.

Không cần biết một sản phẩm CRM cụ thể để làm bài. Mọi dữ liệu và cam kết trong bài là giả lập.

## 2. Hồ sơ tình huống dùng để thực hành

### 2.1. Phạm vi và dữ liệu chung

Doanh nghiệp có hai chi nhánh Bắc và Nam, 100 người dùng và 50.000 hồ sơ. Cả ba nhà cung cấp phải trả lời trên cùng phạm vi 100 tài khoản trong 36 tháng, gồm di chuyển một lần, hỗ trợ và bàn giao khi kết thúc hợp đồng.

Bộ dữ liệu nhỏ sau dùng để kiểm tra hành vi nghiệp vụ, không thay thế kiểm thử với toàn bộ quy mô 50.000 hồ sơ:

| Hồ sơ | Chi nhánh | Mã thành viên | Số tương tác | Điểm cần lưu ý |
|---|---|---|---:|---|
| B01 | Bắc | TV20 | 3 | Dùng chung số liên hệ với N02 |
| B03 | Bắc | TV20 | 4 | Được đề xuất gộp với B01 |
| N02 | Nam | TV21 | 2 | Không được coi là cùng khách chỉ vì chung số liên hệ |

Quản lý vùng có quyền xem cả hai chi nhánh. Nhân viên Bắc chỉ xem dữ liệu Bắc trong kịch bản M1. Dữ liệu ban đầu có ba khách và chín tương tác; sau khi gộp đúng B01 với B03 thì còn hai khách, tổng vẫn là chín tương tác. Trong đó khách sau gộp có bảy tương tác, N02 vẫn có hai.

### 2.2. Ba yêu cầu bắt buộc

| Mã | Kịch bản chung | Bằng chứng đạt |
|---|---|---|
| M1 | Nhân viên Bắc tìm kiếm và xuất hồ sơ; quản lý vùng lặp lại trước gộp | Nhân viên Bắc chỉ thấy và xuất được hai hồ sơ Bắc; quản lý vùng thấy đủ ba |
| M2 | Đề xuất gộp B01 với B03; thử tự duyệt; thử gộp nhầm N02 | Người khác có thẩm quyền duyệt; tự duyệt và gộp nhầm bị từ chối; sau gộp đúng còn hai khách, đủ chín tương tác; có nhật ký cả lần từ chối |
| M3 | Xuất dữ liệu khi kết thúc hợp đồng rồi nhập vào môi trường kiểm tra | Khôi phục được khóa cũ, tương tác, lịch sử gộp và phê duyệt; chủ dữ liệu xác nhận kết quả nhập thử |

M1 phải chạy trên dữ liệu trước gộp. Nếu đã chạy M2 thì cần khôi phục bộ dữ liệu ban đầu trước khi lặp lại M1; không dùng số đếm sau gộp để kết luận M1 thất bại.

### 2.3. Hồ sơ thương mại và điểm đánh giá

Đơn vị chi phí là **triệu đồng, chưa thuế**, không chiết khấu. Kỹ thuật và hỗ trợ chấm trên thang 100 theo bằng chứng demo. Đạt cả M1–M3 mới được xếp hạng.

| Bên | Phí ban đầu | Phí mỗi năm | Phí rời hệ thống | Kết quả bắt buộc hiện tại | Kỹ thuật | Hỗ trợ |
|---|---:|---:|---:|---|---:|---:|
| A | 90 | 36 | 12 | Đạt cả ba | 90 | 80 |
| B | 45 | 42 | 0 | M2 mới có cam kết, chỉ đưa slide | 98 | 90 |
| C | 60 | 40 | 0 | Đạt cả ba | 80 | 85 |

Hội đồng đã công bố bộ trọng số ra quyết định: kỹ thuật **50%**, hỗ trợ **20%**, giá **30%**. Bộ **60%, 20%, 20%** chỉ dùng để phân tích độ nhạy trên cùng tập hồ sơ hợp lệ.

Điểm giá = 100 × chi phí thấp nhất trong nhóm hợp lệ / chi phí bên đang xét.

Chi phí ba năm = phí ban đầu + 3 × phí mỗi năm + phí rời hệ thống.

## 3. Đề bài và sản phẩm phải nộp

Hãy làm trước khi đọc phần tự đối chiếu ở cuối bài.

### Nhiệm vụ A: Chuẩn bị hồ sơ bảo vệ đề xuất

Nộp một bản khuyến nghị tối đa một trang và các phụ lục bằng chứng. Bản khuyến nghị phải có:

1. Phạm vi mua sắm, phiên bản yêu cầu và bộ trọng số chính thức.
2. Kết quả vòng điều kiện bắt buộc, đặc biệt lý do xử lý hồ sơ B.
3. Chi phí ba năm, điểm giá và điểm tổng của các bên được xếp hạng.
4. Bảng độ nhạy, nhận xét thứ hạng và giới hạn của kết luận.
5. Bên được khuyến nghị, rủi ro cần kiểm soát và điều kiện bàn giao sang hợp đồng, nghiệm thu.
6. Những việc cần hội đồng quyết định và những việc BA không tự quyết.

Giữ nguyên độ chính xác trong phép tính; chỉ làm tròn điểm cuối đến hai chữ số thập phân. Không làm tròn điểm giá trước khi nhân trọng số.

### Nhiệm vụ B: Trả lời chất vấn

Chuẩn bị câu trả lời bằng số liệu hoặc bằng chứng cho năm câu hỏi:

- Vì sao không chọn B khi B rẻ nhất và có điểm kỹ thuật cao nhất?
- Vì sao không chọn A khi A có kỹ thuật tốt hơn C?
- Nếu đổi trọng số mà A đứng đầu, có nên sửa bảng chính thức để chọn A?
- Một slide mô tả M2 chứng minh được điều gì, và chưa chứng minh được điều gì?
- Làm sao bảo đảm cam kết xuất dữ liệu không chỉ là một câu trong hồ sơ chào thầu?

Câu trả lời không được dựa vào cảm giác “bên này có vẻ uy tín”. Nếu thiếu bằng chứng, ghi rõ việc phải kiểm tra lại thay vì tự điền kết quả đạt.

### Nhiệm vụ C: Chuyển cam kết thành nghiệm thu

Tạo một bảng truy vết từ M1–M3 đến ca nghiệm thu. Với M2 phải có ca âm từ chối tự duyệt và ca từ chối gộp nhầm N02, không chỉ có ca gộp thành công.

Với M3, dùng **cam kết giả lập để thương lượng**: “Trả đủ dữ liệu trong hai ngày làm việc kể từ khi xác nhận yêu cầu xuất”. Hãy xác định cách đo, bằng chứng bàn giao và tiêu chí nhập thử. Phải ghi riêng các chi tiết còn cần thống nhất, không coi chúng là điều khoản đã được các bên chấp thuận.

### Bộ hồ sơ đầu ra

- Bản khuyến nghị một trang, phiếu chấm và bảng độ nhạy.
- RFI khảo sát năng lực và phụ thuộc; RFP yêu cầu trả lời theo mã M1–M3; RFQ cùng phạm vi chi phí.
- Nhật ký làm rõ và biên bản demo.
- Bảng cam kết, truy vết đến ca nghiệm thu và biên bản kết quả.
- Danh sách điểm chưa đóng, người chịu trách nhiệm và mốc xử lý được đề xuất.

## 4. Tổ chức bằng chứng trước khi tính điểm

### 4.1. Tách ba trạng thái thường bị đánh đồng

| Trạng thái | Ý nghĩa | Cách ghi |
|---|---|---|
| Đã chứng minh | Đã thực hiện đúng kịch bản, có bằng chứng kiểm tra được | Ghi phiên bản, môi trường, dữ liệu, kết quả và người xác nhận |
| Có cam kết | Nhà cung cấp nói sẽ có hoặc sẽ làm, nhưng chưa chứng minh theo yêu cầu | Ghi nguyên nội dung cam kết, phụ thuộc và việc cần chạy lại |
| Chưa đáp ứng hoặc chưa đủ bằng chứng | Kết quả sai hoặc chưa đủ để kết luận đạt | Ghi riêng sai lệch quan sát được và phần còn chưa kiểm tra |

“Chưa đủ bằng chứng” không đồng nghĩa sản phẩm chắc chắn không làm được. Tuy vậy, nó cũng không đủ để vượt vòng bắt buộc tại thời điểm đánh giá này.

Với B, slide có thể chứng minh rằng nhà cung cấp đã mô tả một phương án M2. Slide không chứng minh hệ thống thực sự chặn tự duyệt, giữ đủ tương tác hay ghi nhật ký từ chối. Không suy diễn từ điểm kỹ thuật 98 thành “M2 đạt”.

### 4.2. Phiếu demo tối thiểu

Mỗi lần chạy cần ghi: mã yêu cầu và ca kiểm tra, phiên bản sản phẩm, người thao tác và vai trò, dữ liệu đầu vào, kết quả mong đợi, kết quả thực tế, liên kết bằng chứng, người xác nhận và việc phải kiểm tra lại.

Ví dụ ghi nhận B:

| Trường | Nội dung mẫu |
|---|---|
| Yêu cầu | M2: gộp khách, tách người đề nghị và người duyệt |
| Hình thức quan sát | Nhà cung cấp trình chiếu slide mô tả luồng xử lý |
| Đã chứng minh | Đã trình bày thiết kế dự kiến và nêu cam kết |
| Chưa chứng minh | Chạy trực tiếp trên B01, B03, N02; chặn tự duyệt; số đếm sau gộp; nhật ký từ chối |
| Kết luận hiện tại | Chưa chứng minh đạt M2; không đưa vào tập xếp hạng |
| Việc đề xuất | Yêu cầu chạy lại cùng kịch bản và nộp bằng chứng nếu quy trình mua sắm cho phép |

BA không tự cho B cơ hội riêng hoặc tự đổi hạn nộp. Mọi cơ chế làm rõ, bổ sung và đánh giá lại phải do đầu mối có thẩm quyền quản lý, áp dụng nhất quán. Nếu có phiên đánh giá lại, lưu phiên bản kết quả mới thay vì sửa mất dấu kết luận cũ.

### 4.3. RFI, RFP và RFQ tạo đầu vào gì cho cuộc bảo vệ?

Không cần viết ba bộ hồ sơ dài để trả lời cùng một câu hỏi. Mỗi loại phục vụ một mục đích:

| Hồ sơ | Nội dung tập trung trong bài | Dùng khi bảo vệ |
|---|---|---|
| RFI | Năng lực xử lý 50.000 hồ sơ, khóa đối chiếu khách trùng, giới hạn, phụ thuộc dữ liệu và phân quyền | Chỉ ra giả định, giới hạn sản phẩm và điều kiện triển khai |
| RFP | Trả lời M1–M3 theo sẵn có, cấu hình, tùy chỉnh hoặc chưa đáp ứng; demo theo cùng kịch bản | Chứng minh mức đáp ứng và công việc còn phải giao |
| RFQ | 100 tài khoản, 36 tháng, di chuyển, hỗ trợ, phí rời hệ thống; khoản loại trừ, hiệu lực và thuế tách riêng | Bảo vệ tính tương đương của phạm vi chi phí |

Nhật ký làm rõ cần có mã câu hỏi, phiên bản yêu cầu liên quan, câu trả lời, ảnh hưởng đến phạm vi hoặc chi phí, người xác nhận và phiên bản giải đáp được phát hành. Cùng một phiên bản giải đáp phải được phát cho cả ba bên. Trong bài tập chỉ soạn hồ sơ, không thực hiện liên hệ hay gửi thông tin ra ngoài.

## 5. Cấu trúc một lập luận có thể bảo vệ

Một bản khuyến nghị nên đi theo chuỗi:

**Quy tắc đã công bố → tập hồ sơ đủ điều kiện → phép tính → kết quả → rủi ro và kiểm soát → quyết định cần xin.**

Không mở đầu bằng “tôi thích C”, rồi chọn trọng số để làm C đứng đầu.

### Mẫu một trang

| Phần | Câu hỏi cần trả lời |
|---|---|
| Đề nghị quyết định | Hội đồng cần chốt điều gì, theo bộ tiêu chí nào? |
| Phạm vi | Mua cho ai, trong bao lâu, gồm các khoản nào? |
| Vòng bắt buộc | Ai đạt M1–M3? Bằng chứng nằm ở đâu? Ai chưa đủ điều kiện? |
| Kết quả xếp hạng | Bảng chi phí và điểm tổng có thể tính lại từ dữ liệu nguồn không? |
| Độ nhạy | Kết quả có đổi nếu ưu tiên kỹ thuật cao hơn không? |
| Rủi ro | Điều gì vẫn cần chứng minh hoặc ghi rõ trước khi ký, triển khai và nghiệm thu? |
| Bước tiếp theo | Ai hoàn thiện phần nào, ai xác nhận, ai phê duyệt? |

Bản một trang không phải nơi nhét toàn bộ nhật ký demo. Dùng mã bằng chứng để người chất vấn mở đúng phụ lục. Tránh liên kết chung chung tới cả thư mục khiến không xác định được phiên bản.

### Những cách trả lời cần tránh

- **“B rẻ nên cứ chọn rồi yêu cầu làm sau.”** Cách này biến yêu cầu bắt buộc thành rủi ro triển khai mà chưa có quyết định chấp nhận rõ ràng.
- **“A tốt hơn vì điểm kỹ thuật cao hơn.”** Bỏ qua hỗ trợ, giá và trọng số đã công bố.
- **“Độ nhạy cho thấy A đứng đầu, vậy dùng bộ 60–20–20.”** Đánh tráo một kịch bản phân tích thành quy tắc ra quyết định.
- **“Đã ghi vào hợp đồng thì chắc chắn nghiệm thu được.”** Một câu mơ hồ vẫn khó kiểm tra, dù xuất hiện trong tài liệu chính thức.

## 6. Chuyển cam kết thành điều kiện kiểm tra được

### 6.1. Công thức mô tả

Một cam kết đủ rõ để thiết kế ca kiểm tra cần có:

**Mã cam kết + phạm vi giao + điều kiện bắt đầu + hành vi hoặc kết quả + ngưỡng đạt + phép đo + bằng chứng + người xác nhận.**

Ví dụ “hỗ trợ xuất dữ liệu” chưa đủ. Chưa biết xuất trường nào, có giữ liên kết hay không, ai thực hiện, khi nào hoàn tất và thế nào là dữ liệu sử dụng lại được.

Lưu riêng hai cột:

- **Cam kết được đề xuất hoặc được nhà cung cấp nêu:** còn phải làm rõ, thương lượng và xác nhận.
- **Điều kiện đã được phê duyệt:** có phiên bản và người có thẩm quyền xác nhận để dùng làm căn cứ.

BA diễn đạt tiêu chí và thiết kế phép thử; mua hàng quản lý việc đưa điều khoản vào hồ sơ thương mại, hợp đồng. BA không tự coi đề xuất của mình là thỏa thuận đã ký.

### 6.2. Bảng truy vết mẫu

| Nguồn | Điều kiện nghiệm thu đề xuất | Ca kiểm tra | Bằng chứng cần giữ | Người xác nhận nghiệp vụ |
|---|---|---|---|---|
| M1 | Kết quả tìm kiếm và xuất tuân theo phạm vi chi nhánh của từng vai trò | AC-M1-01, AC-M1-02 | Kết quả tìm kiếm, tệp xuất, vai trò và số đếm | Đại diện nghiệp vụ được phân công |
| M2 | Người đề nghị không tự duyệt; người khác có thẩm quyền duyệt; không gộp N02 do chung liên hệ | AC-M2-01 đến AC-M2-03 | Thao tác bị từ chối, người duyệt, số đếm và nhật ký | Chủ quy trình quản lý khách hàng |
| M3 | Xuất và nhập thử giữ đủ dữ liệu nghiệp vụ và liên kết | AC-M3-01 | Gói xuất, bảng đối chiếu và biên bản nhập thử | Chủ dữ liệu |
| Cam kết giả lập M3 | Bàn giao đủ trong hai ngày làm việc từ lúc xác nhận yêu cầu xuất | AC-M3-02 | Thời điểm xác nhận, thời điểm bàn giao, lịch làm việc đã thống nhất | Đầu mối xác nhận SLA và chủ dữ liệu |

Các vai trò xác nhận trong bảng là đề xuất tổ chức cho bài tập, cần được phân công cụ thể trong kế hoạch thực tế. Không mặc định người xem demo cũng có thẩm quyền nghiệm thu.

### 6.3. Bộ ca nghiệm thu minh họa

**AC-M1-01: Phân quyền nhân viên Bắc**

- Cho trước dữ liệu ba hồ sơ trước gộp và tài khoản nhân viên Bắc.
- Khi tìm kiếm và xuất hồ sơ theo kịch bản chung.
- Thì chỉ có B01 và B03 trong kết quả và tệp xuất; N02 không xuất hiện.
- Bằng chứng phải có cả kết quả tìm kiếm và nội dung xuất. Chỉ chụp màn hình danh sách không chứng minh được quyền xuất.

**AC-M1-02: Quyền quản lý vùng**

- Chạy lại trên cùng trạng thái dữ liệu trước gộp với vai trò quản lý vùng.
- Kết quả tìm kiếm và xuất có đủ B01, B03, N02.
- Không dùng tài khoản quản trị kỹ thuật để thay cho vai trò quản lý vùng.

**AC-M2-01: Từ chối tự duyệt**

- Người có quyền đề nghị tạo đề xuất gộp B01 với B03, rồi thử duyệt chính đề xuất đó.
- Hệ thống từ chối; chưa có gộp thành công; vẫn ba khách và chín tương tác.
- Nhật ký ghi nhận lần từ chối, người thao tác và đề xuất liên quan. Thông báo trên màn hình mà không có nhật ký chưa đủ cho yêu cầu này.

**AC-M2-02: Duyệt hợp lệ và bảo toàn dữ liệu**

- Một người khác có thẩm quyền duyệt đề xuất B01 với B03.
- Sau gộp còn hai khách: khách sau gộp có bảy tương tác; N02 vẫn hai; tổng chín.
- Đối chiếu từng tương tác và liên kết khách, không chỉ tổng số. Kiểm tra truy được B01, B03 về khách sau gộp theo thiết kế đã thống nhất; không tự áp đặt phải giữ mã nào làm mã chính.
- Nhật ký cho biết đề xuất, người đề nghị, người duyệt và kết quả.

**AC-M2-03: Từ chối gộp nhầm N02**

- Trên bộ dữ liệu được đặt lại trước gộp, thử gộp B01 với N02 vì cùng số liên hệ.
- Kết quả mong đợi của tình huống là không cho hoàn tất việc gộp nhầm; ba khách và chín tương tác không đổi; có nhật ký lần từ chối.
- Không coi số liên hệ dùng chung là bằng chứng đủ về cùng một người. Cần thống nhất trước điểm kiểm soát nào từ chối và vai trò nào xử lý, rồi ghi rõ trong bước chạy.

**AC-M3-01: Xuất, nhập lại và đối chiếu**

- Dùng trạng thái đã có một lần gộp đúng, một lần từ chối tự duyệt và một lần từ chối gộp nhầm được lưu trong bộ dữ liệu kiểm tra.
- Xuất gói bàn giao, nhập vào môi trường kiểm tra theo hướng dẫn bàn giao.
- Chủ dữ liệu kiểm tra khóa cũ, ánh xạ khách sau gộp, từng tương tác, lịch sử gộp và phê duyệt; kiểm tra cả bằng chứng từ chối đã yêu cầu ở M2.
- Xác nhận hai khách, chín tương tác và các liên kết đúng. Tệp mở được hoặc tổng số dòng đúng chưa đủ để kết luận toàn bộ dữ liệu có thể sử dụng lại.
- Ghi trường thiếu, liên kết hỏng, bản ghi lặp và kết quả đối chiếu. Với quy mô thật, phạm vi kiểm tra toàn bộ dữ liệu và phương pháp lấy mẫu kiểm tra nội dung phải được thống nhất riêng; ba hồ sơ mẫu không chứng minh đủ 50.000 hồ sơ.

**AC-M3-02: Đo thời gian bàn giao**

- Ghi t0 là thời điểm xác nhận yêu cầu xuất; t1 là thời điểm bàn giao gói dữ liệu đủ theo danh mục đã thống nhất.
- Thời lượng tính theo lịch làm việc đã thống nhất phải không quá hai ngày làm việc.
- Trước khi chốt điều khoản, làm rõ múi giờ, giờ làm việc, ngày nghỉ, quy tắc tính ngày và thế nào là một yêu cầu đã được xác nhận.
- Nếu chỉ gửi một phần, không ghi nhận đã “bàn giao đủ”. Nếu giao lại do thiếu dữ liệu, giữ cả dấu thời gian và phiên bản gói cũ, mới để đánh giá theo quy tắc đã thỏa thuận.
- Biên bản nhập thử của chủ dữ liệu chứng minh chất lượng và khả năng dùng lại. Không tự suy diễn rằng thời gian nhập thử cũng nằm trong hai ngày nếu cam kết chỉ quy định thời hạn bàn giao.

### 6.4. Biên bản nghiệm thu phải kết luận được điều gì?

Một dòng “đã test, OK” không đủ. Biên bản cần truy được từ mã cam kết đến phiên bản ca kiểm tra, dữ liệu đầu, môi trường, kết quả thực tế, bằng chứng, người xác nhận và quyết định đạt hoặc chưa đạt.

Nếu còn lỗi, ghi rõ lỗi nào chặn nghiệm thu, lỗi nào được đề nghị xử lý sau, người có quyền chấp thuận và điều kiện kiểm tra lại. BA báo cáo và khuyến nghị; không tự hạ tiêu chí bắt buộc để đóng hồ sơ.

## 7. Tự đối chiếu kết quả và lập luận

### 7.1. Vòng điều kiện và chi phí

| Bên | Phép tính chi phí ba năm | Chi phí | Được xếp hạng? |
|---|---|---:|---|
| A | 90 + 3 × 36 + 12 | 210 | Có: đạt M1–M3 |
| B | 45 + 3 × 42 + 0 | 171 | Không: M2 mới có cam kết |
| C | 60 + 3 × 40 + 0 | 180 | Có: đạt M1–M3 |

B có chi phí thấp nhất trong cả ba hồ sơ, nhưng không phải chi phí thấp nhất của **nhóm hợp lệ**. Mẫu số so sánh giá vẫn là chi phí từng bên; chi phí tham chiếu ở tử số phải là 180 của C, không phải 171 của B.

Điểm giá của A = 100 × 180 / 210 = 600/7. Điểm giá của C = 100. Giữ dạng chính xác này khi tính tổng.

### 7.2. Bộ trọng số chính thức: 50% – 20% – 30%

| Bên hợp lệ | Phần kỹ thuật | Phần hỗ trợ | Phần giá | Điểm tổng cuối | Hạng |
|---|---:|---:|---|---:|---:|
| A | 0,50 × 90 = 45 | 0,20 × 80 = 16 | 0,30 × (600/7) | 86,71 | 2 |
| C | 0,50 × 80 = 40 | 0,20 × 85 = 17 | 0,30 × 100 = 30 | 87,00 | 1 |

Điểm chưa làm tròn của A là 607/7; C là 87. Khoảng cách chính xác là 2/7 điểm, xấp xỉ 0,29 điểm. Đây là một kết quả sát nhau; nên công khai rủi ro thay vì gọi C là bên vượt trội toàn diện.

### 7.3. Phân tích độ nhạy: 60% – 20% – 20%

Tập hợp lệ vẫn chỉ gồm A và C. Không cho B trở lại bảng chỉ vì đổi trọng số.

| Bên hợp lệ | Phần kỹ thuật | Phần hỗ trợ | Phần giá | Điểm tổng cuối | Hạng |
|---|---:|---:|---|---:|---:|
| A | 0,60 × 90 = 54 | 0,20 × 80 = 16 | 0,20 × (600/7) | 87,14 | 1 |
| C | 0,60 × 80 = 48 | 0,20 × 85 = 17 | 0,20 × 100 = 20 | 85,00 | 2 |

Thứ hạng đổi: A dẫn đầu khi tăng ưu tiên kỹ thuật từ 50% lên 60% và giảm giá từ 30% xuống 20%. Điều này cho thấy khuyến nghị nhạy với mức ưu tiên của hội đồng. Nó không cho phép đổi tiêu chí sau khi xem kết quả để chọn bên mình muốn.

**Khuyến nghị trong đợt đánh giá hiện tại vẫn là C theo bộ 50% – 20% – 30% đã công bố.** Nếu hội đồng muốn xem xét lại ưu tiên, phải xử lý như một thay đổi chính thức của quy trình, có thẩm quyền và dấu vết, không sửa lặng bảng điểm cũ.

### 7.4. Mẫu phát biểu bảo vệ đề xuất

> Tôi đề xuất C theo bộ trọng số kỹ thuật, hỗ trợ, giá 50%, 20%, 30% đã công bố. A và C có bằng chứng đạt cả M1–M3. B chưa chứng minh M2 nên chưa được xếp hạng ở vòng này, dù chi phí ba năm là 171 triệu đồng.
>
> Trong nhóm hợp lệ, A có chi phí 210 triệu đồng và điểm tổng 86,71; C là 180 triệu đồng và 87,00. Chênh lệch điểm nhỏ. Với bộ độ nhạy 60%, 20%, 20%, A lên đầu với 87,14, còn C được 85,00; đây là thông tin về đánh đổi, không phải bộ dùng chốt lựa chọn.
>
> Trước khi hoàn tất hồ sơ thương mại và bàn giao triển khai, đề nghị khóa phiên bản cam kết, tiêu chí nghiệm thu và trách nhiệm xác nhận. M2 phải truy đến ca từ chối tự duyệt; M3 phải có đối chiếu nhập thử của chủ dữ liệu, không chỉ xác nhận đã nhận tệp.

### 7.5. Câu trả lời ngắn khi bị chất vấn

| Chất vấn | Trả lời có thể bảo vệ |
|---|---|
| “B rẻ nhất, sao loại?” | B chưa chứng minh M2. Quy tắc bắt buộc áp dụng trước điểm tổng; giá thấp không bù được thiếu điều kiện. Chỉ đánh giá lại theo cơ chế được phê duyệt, không miễn riêng cho B. |
| “A kỹ thuật hơn, sao không chọn?” | Bộ chính thức cân cả kỹ thuật, hỗ trợ và giá. C dẫn với 87,00 so với 86,71; đồng thời phải báo rõ A có ưu thế kỹ thuật và kết quả rất sát. |
| “Đổi bộ trọng số đi?” | Bộ 60–20–20 đã được báo cáo riêng như độ nhạy. Không dùng nó thay quy tắc đã công bố trong kết luận hiện tại. |
| “M2 có slide rồi còn thiếu gì?” | Thiếu bằng chứng chạy được, các lần từ chối, người duyệt khác người đề nghị và dữ liệu sau gộp. Cần demo trực tiếp, không chỉ lời mô tả. |
| “M3 có hạn hai ngày là đủ chưa?” | Chưa. Cần định nghĩa gói dữ liệu đủ, cách tính thời gian, dấu thời gian bàn giao và đối chiếu nhập thử. Cam kết thời hạn không thay thế tiêu chí đầy đủ dữ liệu. |

## 8. Tự kiểm tra trước khi nộp

- [ ] Không dùng dữ liệu của bài Fit-Gap để tính hoặc xếp hạng ba bên trong bài này.
- [ ] B được ghi là chưa chứng minh đủ điều kiện ở vòng hiện tại, không bị gán kết luận sản phẩm chắc chắn không làm được.
- [ ] Chi phí ba năm gồm phí ban đầu, ba năm phí thường niên và phí rời hệ thống; thuế không bị nhập lẫn vào số liệu chưa thuế.
- [ ] Điểm giá lấy 180 làm chi phí tham chiếu; không làm tròn trung gian.
- [ ] Hai bảng trọng số được tách biệt và kết luận chính thức đề xuất C.
- [ ] M1 chạy trước gộp hoặc trên dữ liệu đã đặt lại đúng trạng thái.
- [ ] M2 có ca từ chối tự duyệt, ca gộp đúng, ca gộp nhầm; đủ chín tương tác và nhật ký.
- [ ] M3 kiểm tra dữ liệu nhập lại và liên kết, không chỉ kiểm tra có tệp xuất.
- [ ] Cam kết giả lập hai ngày làm việc được ghi là đề xuất cần thống nhất, có điểm bắt đầu và cách đo rõ.
- [ ] Hồ sơ chỉ ra ai xác nhận nghiệp vụ, ai quản lý điều khoản và ai quyết định lựa chọn.

Bảo vệ đề xuất không phải tìm cách thắng tranh luận. Mục tiêu là để người quyết định thấy được quy tắc, phép tính, giới hạn bằng chứng và điều kiện kiểm chứng sau mua. Khi chuỗi đó rõ, khuyến nghị có thể được phản biện công bằng và cam kết có thể trở thành kết quả nghiệm thu được.
