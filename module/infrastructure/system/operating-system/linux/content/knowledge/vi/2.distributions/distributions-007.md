# Lựa chọn bản phân phối cho máy cá nhân, máy chủ và hệ thống cũ

Một bản phân phối phù hợp phải chạy được công việc cần làm, được bảo trì trong thời gian cần dùng và nằm trong khả năng quản trị của người vận hành. “Nhẹ nhất”, “mới nhất” hoặc “phổ biến nhất” chỉ là những mô tả riêng lẻ, chưa đủ để quyết định.

Bài học thuộc chương Bản phân phối. Ubuntu là môi trường thực hành của module, nhưng cách lựa chọn được áp dụng cho cả máy cá nhân, máy chủ và phần cứng cũ. Người học sẽ xây dựng yêu cầu, loại ứng viên không phù hợp, kiểm chứng bằng thử nghiệm và ghi lại quyết định trước khi cài đặt hoặc chuyển hệ thống.

## 1. Bắt đầu từ công việc, không bắt đầu từ danh sách tên

Trước khi tìm bản phân phối, hãy mô tả ba nhóm thông tin:

| Nhóm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Công việc | Chạy ứng dụng nào, với dữ liệu và tần suất nào? | Trình duyệt và IDE; API nội bộ; gõ văn bản ngoại tuyến |
| Nền tảng | Máy có CPU, RAM, lưu trữ và thiết bị gì? | CPU x86_64, RAM 8 GiB, SSD, Wi-Fi cần driver |
| Vận hành | Ai cập nhật, ai xử lý lỗi và khi nào cần thay phiên bản? | Một người dùng cá nhân; nhóm trực vận hành; phòng học có quản trị viên |

Phải phân biệt **điều kiện bắt buộc** với **sở thích**. Nếu ứng dụng nghiệp vụ chỉ được hỗ trợ trên một phiên bản RHEL cụ thể, sở thích dùng APT không thể thay thế điều kiện đó. Nếu máy cần hỗ trợ Wi-Fi để làm việc, một desktop đẹp nhưng không có kết nối sử dụng được chưa đạt yêu cầu.

Một cách làm hữu ích là viết mỗi điều kiện dưới dạng có thể kiểm chứng:

- Mở và chỉnh sửa bộ tài liệu đang sử dụng, giữ được định dạng cần thiết.
- Kết nối được Wi-Fi, dùng âm thanh và camera cho một buổi họp thử.
- Khôi phục được ứng dụng và dữ liệu trong khoảng thời gian đã quy định.
- Có cập nhật cho bản phát hành và các gói quan trọng trong thời gian dự kiến vận hành.

“Dễ dùng” hoặc “ổn định” cần được chuyển thành hành vi cụ thể như vậy mới có thể đánh giá nhất quán.

## 2. Bảy tiêu chí để so sánh ứng viên

### 2.1. Tương thích ứng dụng và dữ liệu

Lập danh sách phần mềm bắt buộc, phiên bản hoặc tính năng cần có, định dạng dữ liệu và thiết bị phụ thuộc. Một chương trình mở được tệp chưa chắc giữ nguyên macro, font, plugin hoặc quy trình làm việc.

Với ứng dụng thương mại hoặc tác nhân quản trị hệ thống, phải xem danh sách hệ điều hành được nhà cung cấp hỗ trợ. “Chạy được trong thử nghiệm” và “được nhà cung cấp nhận hỗ trợ” là hai điều kiện khác nhau.

Trên Ubuntu, có thể cân nhắc DEB, Snap, Flatpak hoặc ứng dụng web cho từng nhu cầu, nhưng không mặc định mọi lựa chọn đều có cùng phiên bản và tính năng. Một ứng dụng đóng gói nhiều thư viện vẫn không tự xóa mọi yêu cầu về kernel, GPU hoặc kiến trúc.

### 2.2. Tương thích phần cứng

Kiểm tra CPU, firmware, thiết bị lưu trữ, GPU, card mạng, âm thanh và thiết bị ngoại vi. Với laptop, cần kiểm tra cả sleep/resume, màn hình ngoài và cách dùng hàng ngày.

Có thể tra [danh mục phần cứng được chứng nhận Ubuntu](https://ubuntu.com/certified/search) để tìm cấu hình và phiên bản liên quan. Chứng nhận cho một cấu hình không nên được diễn giải thành bảo đảm cho mọi biến thể máy có tên thương mại gần giống nhau. Ngược lại, không có tên trong danh mục cũng chưa chứng minh máy không hoạt động; khi đó cần thu thập bằng chứng thử nghiệm.

### 2.3. Tài nguyên theo workload

Yêu cầu đủ để khởi động trình cài không phải cấu hình đủ cho công việc. RAM cần tính cả ứng dụng, dữ liệu, dịch vụ, trình duyệt và các công việc chạy đồng thời.

Không gian đĩa cần chừa cho bản cập nhật, cache, log, dữ liệu và các phiên bản kernel hoặc runtime được giữ lại. Tốc độ I/O cũng quan trọng: một ổ cơ cũ có thể khiến mở ứng dụng và cập nhật chậm dù CPU vẫn đủ khả năng xử lý.

Khi đối chiếu yêu cầu, đọc trang của đúng bản phát hành. Không dùng một con số tối thiểu trong bài viết nhiều năm trước cho mọi Ubuntu mới. [Trang tải Ubuntu Desktop](https://ubuntu.com/download/desktop) cung cấp điểm bắt đầu để kiểm tra yêu cầu của các ảnh đang phát hành.

### 2.4. Mô hình cập nhật và vòng đời

Bản phát hành theo phiên bản cho phép lập kế hoạch các mốc nâng cấp nền. Rolling release đưa thay đổi liên tục vào các lần cập nhật, cần cách theo dõi và bảo trì tương ứng.

Ubuntu LTS có chính sách bảo trì dài hơn bản interim, nhưng phạm vi bảo trì còn phụ thuộc gói, thành phần và chương trình áp dụng. Cần kiểm tra [vòng đời Ubuntu](https://ubuntu.com/about/release-cycle), thời điểm hết bảo trì và đường nâng cấp, thay vì chỉ thấy chữ LTS rồi ngừng theo dõi.

Cũng không áp nguyên thời hạn của Ubuntu Desktop cho mọi flavor. Ví dụ chính sách của Xubuntu phân biệt thời hạn cho LTS và bản thông thường trong [trang Releases](https://xubuntu.org/releases/). Khi chọn flavor, cần kiểm tra cả nền Ubuntu và những thành phần do nhóm flavor duy trì.

### 2.5. Khả năng vận hành và hỗ trợ

Tính cả kinh nghiệm của người quản trị, chất lượng tài liệu, nguồn nhân lực và khả năng nhận hỗ trợ. Một máy chạy tốt nhưng không ai biết cách cập nhật hoặc phục hồi sẽ tạo chi phí lâu dài.

Hỗ trợ thương mại, cộng đồng và tài liệu nội bộ có vai trò khác nhau. Nếu cần cam kết hỗ trợ hoặc chứng nhận, phải xác định điều kiện cụ thể. Chẳng hạn [Red Hat Ecosystem Catalog](https://catalog.redhat.com/en/hardware) hỗ trợ đối chiếu phần cứng được chứng nhận trong hệ sinh thái Red Hat.

### 2.6. Bảo vệ và phục hồi dữ liệu

Cần có phương án sao lưu, kiểm tra khôi phục, quản lý thông tin đăng nhập và xử lý cập nhật lỗi. Bản phân phối không tự tạo backup cho mọi dữ liệu chỉ vì nó có công cụ snapshot.

Với máy cá nhân, cần biết cách mở lại dữ liệu và quay về hệ thống trước đó nếu thử nghiệm thất bại. Với máy chủ, phải xác định thời gian gián đoạn chấp nhận được và lượng dữ liệu tối đa có thể mất theo mục tiêu vận hành.

### 2.7. Tổng chi phí sử dụng

Không chỉ tính giá tải ISO. Cần tính thời gian học, cài đặt, sửa lỗi, nâng cấp, hỗ trợ, di chuyển dữ liệu và thay thiết bị. Trên máy cũ, chi phí điện, độ tin cậy của ổ và thời gian người dùng chờ cũng có thể đáng kể.

Tùy tình huống, nâng RAM hoặc chuyển sang SSD có thể hữu ích hơn đổi qua nhiều bản phân phối. Cần đánh giá bằng dữ kiện của máy, không mặc định mua phần cứng hoặc đổi hệ điều hành là đáp án duy nhất.

## 3. Máy cá nhân: ưu tiên quy trình sử dụng hàng ngày

### 3.1. Các yêu cầu thường bị bỏ sót

Ngoài khởi động được desktop, hãy kiểm tra:

- Bộ gõ, bàn phím, tỷ lệ hiển thị và khả năng đọc văn bản.
- Trình duyệt cùng các trang bắt buộc sử dụng.
- Họp trực tuyến, camera, micro và chia sẻ màn hình nếu cần.
- Máy in, máy quét, VPN, thiết bị USB hoặc phần mềm chuyên ngành.
- Sleep/resume, màn hình ngoài và pin trên laptop.
- Cách cài ứng dụng, cập nhật và khôi phục tệp mà người sử dụng hiểu được.

Một người dùng văn phòng có thể ưu tiên desktop tích hợp sẵn. Một lập trình viên cần container, trình biên dịch và GPU lại có thêm điều kiện về phiên bản và driver. Không dùng cùng một đánh giá cho cả hai chỉ vì đều là laptop.

### 3.2. Điểm xuất phát trong phạm vi Ubuntu

**Ubuntu Desktop LTS còn được hỗ trợ** là ứng viên hợp lý cho môi trường học module này khi máy đáp ứng yêu cầu: người học có thể đọc tài liệu, sử dụng trình duyệt và thực hành terminal trên cùng hệ thống.

Nếu muốn giao diện hoặc mức dùng tài nguyên nền khác, có thể thử flavor như Xubuntu hoặc Lubuntu ở bản còn được hỗ trợ, sau khi kiểm tra phần cứng và ứng dụng. Xubuntu có các ảnh tải chính thức trong [trang Download](https://xubuntu.org/download/); các thông tin về bản và kiến trúc cần đọc theo ảnh cụ thể.

Nếu cân nhắc Fedora, Debian hoặc một lựa chọn khác, áp cùng bộ tiêu chí. Một bản có công nghệ mới có thể phù hợp thiết bị hoặc ứng dụng mới, nhưng cần xem nhịp nâng cấp có phù hợp khả năng bảo trì của người dùng không.

### 3.3. Đừng thay hệ điều hành trước khi kiểm tra ứng dụng quan trọng

Nếu một quy trình bắt buộc chưa có giải pháp Linux đáp ứng được, có thể cân nhắc giữ hệ hiện tại, dùng máy ảo để học Linux hoặc bố trí một máy riêng. VM giúp thử lệnh và ứng dụng, nhưng không chứng minh driver của laptop sẽ hoạt động khi cài Linux trực tiếp.

Nếu chọn dual boot, cần thiết kế riêng cho dữ liệu, firmware, mã hóa và khả năng quay lại. Bài này chỉ đưa ra quyết định lựa chọn; việc sửa phân vùng và cài đặt cần quy trình riêng sau khi có bản sao dữ liệu phù hợp.

## 4. Máy chủ: ưu tiên workload, vòng đời và khả năng phục hồi

### 4.1. Xác định vai trò trước khi chọn tên hệ điều hành

Một máy chủ API nhỏ, một máy cơ sở dữ liệu và một hệ lưu trữ có thể cùng dùng Ubuntu Server nhưng có yêu cầu rất khác nhau. Cần biết:

| Nội dung | Dữ kiện cần có |
| --- | --- |
| Workload | Ứng dụng, phiên bản, phụ thuộc, lưu lượng và loại dữ liệu |
| Tương thích | Hệ điều hành/kiến trúc được nhà cung cấp hỗ trợ |
| Tài nguyên | CPU, RAM, dung lượng, độ trễ lưu trữ và mạng |
| Vận hành | Tài khoản, truy cập từ xa, cập nhật, log và giám sát |
| Phục hồi | Backup, quy trình dựng lại, thời gian gián đoạn và kiểm tra khôi phục |
| Vòng đời | Thời hạn bảo trì, lịch nâng cấp và người chịu trách nhiệm |

Không cài desktop vào máy chủ chỉ để tránh học quản trị từ xa nếu workload không dùng đến giao diện đó. Ngược lại, cũng không coi GUI là nguyên nhân tự động làm mọi hệ thống không an toàn; quyết định cần dựa vào vai trò và tập thành phần thật.

### 4.2. Những nhóm ứng viên thường gặp

- **Ubuntu Server LTS:** phù hợp để đánh giá khi nhóm dùng APT, có công cụ và ứng dụng hỗ trợ Ubuntu, cần nhánh bảo trì dài cùng kế hoạch nâng cấp rõ.
- **Debian stable:** là ứng viên khi workload, chính sách gói và năng lực nhóm phù hợp; phải đối chiếu phiên bản phần mềm cùng thời hạn bảo trì cụ thể.
- **RHEL hoặc SUSE Linux Enterprise:** cần xem xét khi ứng dụng, phần cứng hoặc yêu cầu hỗ trợ doanh nghiệp gắn với các sản phẩm đó.
- **Ảnh cloud tối giản:** có thể phù hợp khi triển khai tự động tốt, biết gói phải bổ sung và có cách thu log, phục hồi instance.

Đây là các hướng đánh giá, không phải xếp hạng tốt nhất. Không thay một hệ điều hành được chứng nhận bằng một bản cùng họ mà chưa đối chiếu điều kiện nhà cung cấp.

### 4.3. Chọn đúng ảnh và nền triển khai

Một ISO cài Server, một ảnh cloud và một container không phải cùng artifact. Container thường dùng chung kernel với host; máy ảo có kernel và quy trình boot của riêng nó. Kiểm thử ứng dụng trong container không đủ để xác nhận driver lưu trữ hoặc quá trình boot của máy vật lý.

Trên cloud, ảnh cần đúng nhà phát hành, phiên bản, kiến trúc và nền tảng. Không chỉ nhìn tên hiển thị gần giống Ubuntu. Cấu hình khởi tạo, tài khoản, khóa và mạng cũng thuộc thiết kế triển khai.

### 4.4. Phần mềm mới không luôn yêu cầu đổi toàn bộ hệ điều hành

Nếu chỉ một ứng dụng cần phiên bản mới, hãy kiểm tra các phương thức được hỗ trợ: nguồn gói phù hợp, bản phân phối ứng dụng, container hoặc môi trường thực thi riêng. Mỗi lựa chọn có trách nhiệm cập nhật và dữ liệu riêng.

Không thêm kho của một bản Ubuntu khác hoặc trộn kho Debian để giải quyết nhanh. Một phụ thuộc được thỏa mãn bằng thao tác không kiểm soát có thể làm nền hệ thống khó nâng cấp và phục hồi.

## 5. Hệ thống cũ: tuổi máy chưa cho biết khả năng sử dụng

### 5.1. Phân loại nút thắt

Máy cũ có thể gặp một hoặc nhiều vấn đề:

1. **CPU hoặc kiến trúc không còn được ảnh đích hỗ trợ.**
2. **RAM ít so với workload hiện tại.**
3. **Lưu trữ chậm, thiếu chỗ hoặc có vấn đề độ tin cậy.**
4. **GPU/card mạng cần driver không phù hợp với nền mới.**
5. **Ứng dụng hiện đại đòi hỏi nhiều tài nguyên hơn công việc trước đây.**

Đổi desktop có thể giảm phần tài nguyên nền, nhưng không làm một trình duyệt với nhiều tab nặng trở nên miễn phí. Cũng không sửa được ổ sắp hỏng hoặc đáp ứng một tập lệnh CPU mà phần cứng không có.

### 5.2. Kiểm tra 32-bit và 64-bit cẩn thận

Phân biệt ba điều:

- CPU hỗ trợ tập lệnh và chế độ nào.
- Hệ điều hành đang chạy là kiến trúc nào.
- Ảnh muốn cài yêu cầu kiến trúc và mức CPU nào.

Một hệ đang chạy 32-bit có thể nằm trên CPU hỗ trợ 64-bit. Ngược lại, nhìn tên “PC” hoặc tuổi máy không đủ để chọn ảnh amd64. Trên Linux có thể dùng `lscpu` và thông tin thiết bị để kiểm tra; trong VM, thông tin phản ánh CPU ảo được cung cấp cho khách.

Không nên lặp lại khuyến nghị cũ rằng “cứ dùng Debian mới nhất cho mọi máy 32-bit”. Ví dụ, [release notes Debian 13 về i386](https://www.debian.org/releases/trixie/release-notes/issues.html) cho biết i386 không còn là kiến trúc cài đặt thông thường với kernel và installer chính thức. Trường hợp chạy ứng dụng 32-bit trên hệ amd64 khác với cài một hệ 32-bit đầy đủ lên CPU chỉ có 32-bit.

Nếu phần cứng chỉ chạy được các hệ đã hết bảo trì, cần đánh giá lại vai trò của nó. Một thiết bị dành cho bài học ngoại tuyến có yêu cầu khác máy dùng tài khoản nhạy cảm và truy cập Internet hàng ngày. Không mặc định một bản cũ tải được là lựa chọn còn được duy trì.

### 5.3. Chọn desktop gọn khi workload thực sự hưởng lợi

Với máy x86_64 còn đủ khả năng, có thể thử một flavor dùng desktop gọn hơn, chẳng hạn Xubuntu hoặc Lubuntu. Tuy nhiên phải kiểm tra:

- Bản phát hành cụ thể còn được hỗ trợ.
- CPU/firmware nằm trong phạm vi của ảnh.
- Ứng dụng cần thiết vẫn có và hoạt động đúng.
- Mức RAM, thời gian mở ứng dụng và độ phản hồi khi làm việc thật đạt yêu cầu.

Không chọn một bản flavor cổ chỉ vì nó có mức RAM tối thiểu thấp trong bài viết cũ. Giảm nhu cầu nền phải đi cùng một môi trường còn có thể bảo trì.

### 5.4. Đổi vai trò có thể hợp lý hơn ép làm mọi việc

Một máy không còn phù hợp họp trực tuyến và duyệt web nặng có thể vẫn hữu ích cho thực hành dòng lệnh, gõ văn bản hoặc một dịch vụ nhỏ, nếu phần cứng và nền phần mềm còn đáp ứng yêu cầu.

Không chuyển máy cũ thành server quan trọng chỉ vì nó rảnh. Cần xét độ tin cậy, backup, điện năng, nhiệt và khả năng thay thế. Đối với dữ liệu quan trọng, hiệu quả vận hành không chỉ được đo bằng việc boot được Linux.

## 6. Quy trình lựa chọn có thể lặp lại

```mermaid
flowchart TD
    A[Mô tả workload, phần cứng và người vận hành] --> B[Đặt điều kiện bắt buộc]
    B --> C[Loại ứng viên sai kiến trúc, thiếu ứng dụng hoặc hết bảo trì]
    C --> D[Chọn 2 đến 3 ứng viên còn phù hợp]
    D --> E[Kiểm tra tài liệu chính thức và thử nghiệm]
    E --> F{Đạt các điều kiện bắt buộc?}
    F -- Chưa --> G[Đổi ứng viên hoặc xem lại yêu cầu]
    G --> D
    F -- Có --> H[So chi phí, trải nghiệm và khả năng bảo trì]
    H --> I[Ghi quyết định cùng phương án triển khai và phục hồi]
```

### Bước 1 — Viết một trang yêu cầu

Đừng bắt đầu với quá nhiều ứng viên. Ghi rõ dữ kiện đã biết và phần chưa biết. Nếu chưa biết ứng dụng nghiệp vụ hỗ trợ Linux nào, cần xác minh trước khi đầu tư nhiều thời gian thử giao diện.

### Bước 2 — Dùng điều kiện loại, rồi mới chấm ưu tiên

Một ứng viên không chạy ứng dụng bắt buộc phải bị loại, dù giao diện được chấm điểm rất cao. Không để tổng điểm sở thích che lấp lỗi ở điều kiện bắt buộc.

Ví dụ mẫu kiểm tra:

| Điều kiện bắt buộc | Ứng viên A | Ứng viên B | Bằng chứng cần lưu |
| --- | --- | --- | --- |
| Có ảnh hỗ trợ kiến trúc CPU | Đạt/chưa rõ/không đạt | Đạt/chưa rõ/không đạt | Trang tải và yêu cầu CPU |
| Còn bảo trì đủ thời gian dự kiến | Đạt/chưa rõ/không đạt | Đạt/chưa rõ/không đạt | Trang vòng đời, ngày kiểm tra |
| Ứng dụng bắt buộc hoạt động | Đạt/chưa rõ/không đạt | Đạt/chưa rõ/không đạt | Bộ kiểm thử công việc và phiên bản |
| Thiết bị thiết yếu hoạt động | Đạt/chưa rõ/không đạt | Đạt/chưa rõ/không đạt | Kết quả thử trên máy thật |
| Có phương án phục hồi khả thi | Đạt/chưa rõ/không đạt | Đạt/chưa rõ/không đạt | Quy trình và kết quả thử khôi phục |

“Chưa rõ” không được tự đổi thành “đạt”. Nó chỉ ra bằng chứng cần bổ sung.

### Bước 3 — Thử đúng môi trường

- Dùng **VM** để học công cụ, thử gói, service và quy trình quản trị.
- Dùng **live USB** để quan sát phần cứng thật trước khi cài, khi ảnh hỗ trợ cách thử đó.
- Dùng **máy thử hoặc phân vùng được chuẩn bị riêng** để kiểm tra quy trình cài và workload dài hơn, sau khi có kế hoạch dữ liệu.

[Tài liệu Try Ubuntu Desktop](https://ubuntu.com/desktop/docs/en/latest/tutorial/try-ubuntu-desktop/) hướng dẫn vào phiên thử. Phiên thử không tự cài Ubuntu lên ổ, nhưng người dùng vẫn có thể sửa dữ liệu nếu chủ động mở và ghi vào ổ trong máy. Khi đánh giá chỉ cần tránh thao tác ghi lên dữ liệu đang dùng.

Live USB giúp kiểm tra nhiều thiết bị, nhưng tốc độ USB, giới hạn phiên live và driver chưa cài bổ sung có thể làm kết quả khác bản cài hoàn chỉnh. Ghi rõ điều kiện thay vì coi mọi số đo là hiệu năng cuối cùng.

### Bước 4 — Đo tác vụ thật

Định nghĩa bài thử ngắn: mở bộ tài liệu mẫu, thực hiện cuộc gọi thử, chạy build đại diện hoặc khởi động dịch vụ với dữ liệu giả lập. Với mỗi bài, ghi phiên bản hệ điều hành, ứng dụng, cấu hình máy và kết quả.

Nếu so tốc độ, giữ điều kiện đồng nhất: cùng dữ liệu, cùng số tác vụ chạy đồng thời, phân biệt lần khởi chạy đầu với lần đã có cache. Không biến một lần đo thành kết luận tổng quát cho cả bản phân phối.

### Bước 5 — Ghi quyết định và lịch xem lại

Bản quyết định nên có tên và phiên bản ứng viên được chọn, lý do đạt yêu cầu, các giới hạn còn lại, người quản trị, nguồn phần mềm và thời điểm xem lại trước khi hết bảo trì. Như vậy, quyết định có thể được đánh giá lại khi workload hoặc phần cứng đổi.

## 7. Thực hành thu thập dữ kiện trên Ubuntu

Các lệnh sau chỉ đọc thông tin. Không cần cài lại, sửa phân vùng, thay kernel hoặc đổi cấu hình mạng để hoàn thành bài.

### 7.1. Hệ điều hành và CPU

```bash
cat /etc/os-release
uname -r
uname -m
lscpu
```

Ghi tên bản phát hành, kernel, kiến trúc kernel và các chế độ CPU mà môi trường báo cáo. `uname -m` phản ánh môi trường kernel đang chạy; riêng lệnh này không chứng minh mọi khả năng của CPU thật khi máy nằm trong môi trường ảo hóa.

Nếu `lscpu` không sẵn có trong ảnh tối giản, dùng hồ sơ phần cứng hoặc công cụ được môi trường cung cấp, ghi rõ giới hạn quan sát.

### 7.2. RAM và lưu trữ

```bash
free -h
lsblk -o NAME,TYPE,SIZE,ROTA,FSTYPE,MOUNTPOINTS
df -h /
```

`free` cho biết trạng thái bộ nhớ ở thời điểm đọc. Với Linux, cần xét cả thông tin bộ nhớ có thể sử dụng, không chỉ giá trị RAM hoàn toàn trống.

`lsblk` giúp thấy thiết bị và phân vùng. Cột `ROTA` là thông tin kernel nhận được về tính quay của thiết bị; trong VM hoặc qua một số lớp lưu trữ, nó không đủ để khẳng định loại đĩa vật lý. `df` cho biết không gian filesystem đang gắn, khác tổng dung lượng phần cứng.

Các lệnh này không phải phép kiểm tra sức khỏe ổ. Nếu có dấu hiệu lỗi I/O, cần một quy trình chẩn đoán riêng trước khi dùng máy cho dữ liệu quan trọng.

### 7.3. Thiết bị mạng và đồ họa

Nếu công cụ có sẵn:

```bash
lspci -nn
lsusb
ip -brief address
```

Thông tin thiết bị giúp tìm đúng model hoặc ID khi đọc tài liệu driver. Có địa chỉ IP chứng minh một phần kết nối đã được cấu hình; không tự chứng minh DNS, Internet, VPN hoặc mọi mạng cần dùng đều hoạt động.

Trong bài lựa chọn, chỉ thu thập thông tin. Việc cấu hình Netplan, driver hoặc firmware cần thực hiện theo bài và quy trình riêng sau khi xác định nguyên nhân.

### 7.4. Bài thử cho từng nhóm máy

| Loại hệ thống | Bài thử đề xuất | Điều phải ghi rõ |
| --- | --- | --- |
| Máy cá nhân | Mở ứng dụng bắt buộc, tệp mẫu, âm thanh/camera và màn hình ngoài | Môi trường live hay bản cài; phần nào chưa thử |
| Máy chủ | Dựng service trên VM thử, khởi động lại VM và phục hồi dữ liệu mẫu | Gói, cấu hình, log, thời gian và kết quả khôi phục |
| Máy cũ | Mở tác vụ thật với số ứng dụng thường dùng | RAM, loại lưu trữ, độ phản hồi và giới hạn workload |

Chỉ thực hiện bài thử phù hợp môi trường được chuẩn bị. Không khởi động lại hoặc thay cấu hình máy đang phục vụ công việc chỉ để điền bảng học tập.

## 8. Ba ca lựa chọn mẫu

Các ca dưới đây độc lập và là dữ kiện giả định cho bài học, không phải benchmark hoặc cấu hình tối thiểu chính thức.

### Ca A — Laptop cá nhân của người học

**Dữ kiện:** CPU x86_64, RAM 16 GiB, SSD; dùng trình duyệt, IDE và họp trực tuyến. Người dùng cần học APT, Snap, Netplan theo module và có thể tự cập nhật định kỳ. Wi-Fi, camera và màn hình ngoài là thiết bị bắt buộc.

**Cách giải:** đưa Ubuntu Desktop LTS còn được hỗ trợ vào danh sách ngắn; tra đúng model phần cứng và thử các thiết bị. Kiểm tra IDE và quy trình họp trước khi cài. Nếu ứng dụng bắt buộc có giới hạn, dùng VM để học trước trong khi xử lý giới hạn đó.

**Bằng chứng còn cần:** phiên bản Ubuntu cụ thể, model GPU/Wi-Fi, kết quả cuộc gọi thử và cách khôi phục dữ liệu cũ. Cấu hình RAM cao không tự giải quyết tương thích phần cứng.

### Ca B — Máy chủ ứng dụng nội bộ

**Dữ kiện:** VM x86_64 có RAM 8 GiB, workload API; ứng dụng xác nhận hỗ trợ Ubuntu LTS và Debian stable. Nhóm đang quản trị Ubuntu, dùng tự động hóa với APT, có backup và muốn duy trì dịch vụ trong ba năm. Chưa chọn phiên bản OS.

**Cách giải:** ưu tiên đánh giá Ubuntu Server LTS vì phù hợp kỹ năng và công cụ hiện có, đồng thời kiểm tra phiên bản đáp ứng thời gian bảo trì dự kiến. Cần dựng thử ứng dụng, đo workload và kiểm tra phục hồi; không có dữ kiện để kết luận 8 GiB chắc chắn đủ cho mọi tải.

**Bằng chứng còn cần:** phiên bản ứng dụng, ma trận hỗ trợ phiên bản Ubuntu, nguồn gói, kết quả tải thử và kế hoạch nâng cấp. Không chỉ lấy “ba năm” trừ từ ngày phát hành mà bỏ qua phạm vi gói được duy trì.

### Ca C — Máy tính cũ để đọc tài liệu và duyệt web cơ bản

**Dữ kiện:** CPU hỗ trợ 64-bit, RAM 4 GiB, ổ cơ, cần trình duyệt với vài trang học tập và gõ văn bản. Không cần phần mềm độc quyền. Chưa biết GPU và sức khỏe ổ.

**Cách giải:** thử một flavor Ubuntu với desktop gọn, như Xubuntu hoặc Lubuntu ở phiên bản còn được hỗ trợ, nếu yêu cầu CPU của ảnh được đáp ứng. Chạy đúng các trang cần dùng và kiểm tra độ phản hồi. Đánh giá ổ lưu trữ trước khi đưa dữ liệu quan trọng vào máy.

**Bằng chứng còn cần:** model CPU/GPU, trạng thái ổ, khả năng nâng phần cứng và kết quả workload. Nếu tác vụ vẫn quá nặng, cần giới hạn công việc, nâng phần cứng hợp lý hoặc đổi vai trò; không mặc định bản càng cũ sẽ giải quyết được vấn đề.

## 9. Những lựa chọn thường gây tốn công về sau

| Cách chọn | Vấn đề | Cách sửa |
| --- | --- | --- |
| Chọn theo ảnh chụp desktop | Bỏ qua ứng dụng, driver và bảo trì | Kiểm tra tác vụ bắt buộc trước thẩm mỹ |
| Chọn bản cũ vì thấy chạy nhanh | Có thể đã hết bảo trì hoặc thiếu ứng dụng cần dùng | Xem vòng đời và thử bản được hỗ trợ |
| Chọn rolling chỉ để có một gói mới | Kéo theo thay đổi toàn nền và quy trình cập nhật | Đánh giá nhu cầu của gói cùng các phương án được hỗ trợ |
| Chọn bản enterprise chỉ vì nghe ổn định | Có thể không phù hợp ứng dụng hoặc điều kiện hỗ trợ | Đối chiếu workload và thỏa thuận thực tế |
| Dùng VM để khẳng định Wi-Fi laptop tương thích | VM thường không kiểm tra trực tiếp driver Wi-Fi của host | Thử phần cứng thật bằng môi trường phù hợp |
| Cài Minimal để giải quyết mọi máy ít RAM | Tập gói nhỏ chưa đáp ứng desktop và workload | Tính cả ứng dụng, không chỉ nền OS |
| Thay distro nhiều lần mà không ghi dữ kiện | Không biết nguyên nhân tốt/xấu giữa các lần thử | Giữ một bộ tác vụ và ghi điều kiện đo |

## 10. Tự kiểm tra và tự đối chiếu

### Câu hỏi

1. Máy cá nhân khởi động live USB được nhưng chưa thử camera, sleep/resume và phần mềm công việc. Đã đủ cơ sở để kết luận phù hợp chưa?
2. Vì sao máy đang chạy hệ 32-bit chưa đủ để kết luận CPU chỉ hỗ trợ 32-bit?
3. Một bản phân phối được nhiều người gọi là nhẹ có bảo đảm trình duyệt nặng chạy tốt trên RAM ít không?
4. Máy chủ có đủ RAM và CPU, nhưng ứng dụng chỉ được hỗ trợ trên một hệ điều hành khác. Cần đánh giá điều gì?
5. Nếu một flavor dựa trên Ubuntu LTS, có thể tự áp nguyên thời hạn hỗ trợ của mọi thành phần Ubuntu Desktop cho flavor đó không?
6. Vì sao phương án backup chưa được thử khôi phục là một điểm chưa rõ trong quyết định lựa chọn?

### Gợi ý đối chiếu

1. Chưa. Boot chỉ chứng minh một phần khả năng hoạt động; cần kiểm tra điều kiện bắt buộc và ghi rõ phần chưa xác minh.
2. Kiến trúc hệ điều hành và khả năng CPU là hai lớp khác nhau. Cần đọc thông tin CPU, ảnh đích và firmware tương ứng.
3. Không. Desktop gọn chỉ giảm một phần tài nguyên nền; nhu cầu của trang web và ứng dụng vẫn tồn tại.
4. Cần xem khả năng tương thích, chứng nhận, điều kiện nhận hỗ trợ và rủi ro vận hành, không chỉ khả năng khởi chạy thử.
5. Không. Phải xem chính sách của bản flavor và phạm vi thành phần, nguồn gói, chương trình bảo trì áp dụng.
6. Chưa có bằng chứng rằng dữ liệu và hệ thống có thể được phục hồi trong điều kiện cần thiết. Cần kiểm tra quy trình trên môi trường phù hợp.

Một quyết định lựa chọn hoàn chỉnh phải nêu được hệ điều hành cùng phiên bản, công việc cần chạy, bằng chứng tương thích và kế hoạch bảo trì/phục hồi. Khi có bốn phần đó, việc cài đặt Ubuntu, quản lý gói, cấu hình mạng và nâng cấp LTS mới có nền tảng rõ ràng để tiếp tục.