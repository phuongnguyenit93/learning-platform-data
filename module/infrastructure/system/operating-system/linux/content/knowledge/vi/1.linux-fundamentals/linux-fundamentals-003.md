# Vai trò của Linux trên máy trạm, máy chủ và hạ tầng đám mây

Linux có thể xuất hiện trên chiếc máy tính dùng để lập trình, máy chủ chạy ứng dụng trong phòng máy và máy ảo thuê từ nhà cung cấp đám mây. Những môi trường này cùng sử dụng nhiều khái niệm nền tảng như tiến trình, bộ nhớ, tệp, tài khoản và mạng, nhưng mục tiêu vận hành khác nhau. Hiểu sự khác biệt giúp bạn chọn đúng cách cài đặt, quản trị và chẩn đoán một hệ thống.

Trong module **OPERATING_SYSTEM_LINUX**, Ubuntu là môi trường thực hành để học cài đặt, quản trị và chẩn đoán Linux trên máy trạm và máy chủ. Bài này xây dựng bức tranh tổng thể trước khi đi vào các thao tác như quản lý nhân Linux, cài phần mềm bằng APT hoặc Snap, cấu hình mạng với Netplan và nâng cấp bản LTS.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt vai trò của Linux trên máy trạm, máy chủ và hạ tầng đám mây.
- Giải thích mối liên hệ giữa nhân Linux, bản phân phối và ứng dụng.
- Nhận diện các ưu tiên vận hành khác nhau: trải nghiệm người dùng, tính sẵn sàng, khả năng tự động hóa và khả năng phục hồi.
- Phân biệt máy ảo, container và hệ điều hành của máy chủ chạy chúng.
- Dùng một số lệnh chỉ đọc để khảo sát môi trường Ubuntu và đặt câu hỏi chẩn đoán phù hợp.

## 2. Một nền tảng, nhiều vai trò

Ở nghĩa hẹp, **Linux là nhân hệ điều hành**: thành phần trung gian giữa phần cứng và chương trình, quản lý những tài nguyên như CPU, bộ nhớ, thiết bị và tiến trình. Trong cách nói hằng ngày, “hệ thống Linux” thường chỉ cả một bản phân phối đã tích hợp nhân Linux với thư viện, công cụ quản trị, trình quản lý gói và các thành phần khác.

Ubuntu là một bản phân phối như vậy. Trên Ubuntu Desktop, người dùng thường làm việc qua môi trường đồ họa. Trên Ubuntu Server, công việc thường tập trung vào dịch vụ và quản trị từ xa; một hệ thống có thể được vận hành hoàn toàn qua dòng lệnh. Sự khác biệt này không có nghĩa Desktop không thể chạy dịch vụ hay Server không thể cài giao diện đồ họa. Đó là sự khác nhau về lựa chọn thành phần mặc định và mục đích sử dụng.

```text
Người dùng hoặc hệ thống khác
              |
       Ứng dụng và dịch vụ
              |
Thư viện, công cụ, trình quản lý dịch vụ
              |
          Nhân Linux
              |
  Phần cứng thật hoặc phần cứng ảo
```

Một ứng dụng web trên máy trạm của lập trình viên và ứng dụng tương tự trên máy chủ đều có thể là các tiến trình Linux. Tuy nhiên, việc chạy thành công trên máy trạm chỉ chứng minh được một phần yêu cầu. Đưa ứng dụng vào vận hành còn cần quản lý tài khoản, khởi động dịch vụ, lưu trữ, cập nhật, giám sát, sao lưu và xử lý sự cố.

## 3. Linux trên máy trạm

**Máy trạm** trong bài này là máy mà một người trực tiếp sử dụng để làm việc. Các công việc điển hình gồm lập trình, duyệt web, xử lý tài liệu, phân tích dữ liệu hoặc quản trị những hệ thống khác.

### 3.1. Vai trò chính

Linux cung cấp một môi trường làm việc nơi công cụ dòng lệnh và công cụ đồ họa có thể bổ trợ nhau. Lập trình viên có thể sửa mã bằng trình soạn thảo, chạy chương trình trong terminal, dùng Git và kiểm tra ứng dụng cục bộ. Quản trị viên có thể dùng máy trạm để kết nối SSH vào các máy chủ.

Một lợi ích thực tế là khả năng làm quen với nhiều công cụ cũng xuất hiện ở phía máy chủ. Các thao tác đọc nhật ký, kiểm tra dung lượng và xem tiến trình có thể được học ngay trên máy cá nhân. Tuy vậy, phiên bản gói, kiến trúc CPU, biến môi trường, quyền truy cập và cấu hình mạng vẫn có thể khác giữa máy cá nhân và môi trường triển khai.

### 3.2. Những ưu tiên riêng

Trên máy trạm, khả năng hỗ trợ phần cứng và sự thuận tiện ảnh hưởng trực tiếp đến trải nghiệm:

- Wi-Fi, Bluetooth, camera, âm thanh và màn hình ngoài phải hoạt động phù hợp với nhu cầu.
- Máy tính xách tay cần xem xét trạng thái ngủ, pin và việc chuyển đổi mạng.
- Các ứng dụng bắt buộc cho công việc phải có bản hỗ trợ Linux hoặc có phương án thay thế đã kiểm chứng.
- Dữ liệu cá nhân, khóa SSH và thông tin xác thực cần được bảo vệ, kể cả khi chỉ có một người dùng chính.

Không nên kết luận rằng mọi phần mềm hoặc thiết bị đều dùng được trên Linux chỉ vì hệ điều hành đã cài đặt thành công. Trước khi chuyển máy làm việc chính sang Linux, cần kiểm tra những công cụ và thiết bị thực tế mà công việc phụ thuộc vào.

### 3.3. Ví dụ với Ubuntu

Một học viên dùng Ubuntu Desktop để phát triển ứng dụng web. Trình soạn thảo và trình duyệt phục vụ công việc tương tác; terminal được dùng để chạy ứng dụng và đọc lỗi. Một máy ảo Ubuntu Server chạy trên máy trạm được dành cho thực hành quản trị.

Cách tổ chức này giúp phân biệt hai vai trò: máy trạm phục vụ người đang làm việc, còn máy ảo đóng vai trò hệ thống cung cấp dịch vụ. Sự phân chia giúp học viên thử thao tác quản trị trong môi trường có thể khôi phục mà không gây ảnh hưởng trực tiếp đến công việc hằng ngày.

## 4. Linux trên máy chủ

**Máy chủ** là hệ thống cung cấp dịch vụ cho các máy hoặc người dùng khác. Dịch vụ có thể là web, cơ sở dữ liệu, lưu trữ tệp, phân giải tên miền hoặc xử lý tác vụ nền. Máy chủ có thể là máy vật lý hoặc máy ảo; không nhất thiết phải là một thiết bị có hình dạng đặc biệt.

### 4.1. Từ “chạy được” đến “vận hành được”

Trên máy trạm, người dùng có thể chạy ứng dụng trong terminal rồi đóng khi xong. Trên máy chủ, dịch vụ thường cần tiếp tục hoạt động khi quản trị viên ngắt kết nối. Điều này đặt ra các câu hỏi:

- Tiến trình nào chịu trách nhiệm cung cấp dịch vụ?
- Dịch vụ có tự khởi động khi hệ thống khởi động không?
- Dịch vụ chạy bằng tài khoản nào và được phép đọc, ghi những dữ liệu nào?
- Nếu tiến trình thoát, hệ thống có phát hiện và xử lý không?
- Nhật ký nằm ở đâu, được giữ trong bao lâu và có chứa dữ liệu nhạy cảm không?
- Dữ liệu được sao lưu ở đâu, và việc khôi phục đã được kiểm tra chưa?

Trên các hệ thống Ubuntu sử dụng systemd, nhiều dịch vụ được quản lý qua `systemctl`, và nhật ký có thể được truy vấn bằng `journalctl`. Đây là công cụ thực hiện một phần công việc vận hành; chỉ cài một dịch vụ không tự tạo ra kế hoạch giám sát, sao lưu hay phục hồi.

### 4.2. Tính sẵn sàng và khả năng dự đoán

Máy chủ cần một quy trình thay đổi có thể kiểm soát. Cài gói mới, sửa cấu hình mạng, cập nhật nhân hoặc nâng cấp hệ điều hành đều có thể ảnh hưởng đến dịch vụ. Vì vậy, người quản trị phải biết mục đích thay đổi, tác động dự kiến, cách xác nhận kết quả và cách phục hồi khi xảy ra lỗi.

Ví dụ, một cập nhật có thể yêu cầu khởi động lại để hệ thống sử dụng nhân mới. Trên máy cá nhân, người dùng thường có thể tự chọn thời điểm thuận tiện. Trên máy chủ đang phục vụ khách hàng, cần xem xét cửa sổ bảo trì, khả năng chuyển tải và thứ tự khởi động lại các thành phần.

Bản LTS của Ubuntu là một lựa chọn có thể phù hợp cho môi trường cần chu kỳ hỗ trợ dài và kế hoạch nâng cấp ổn định. Tuy nhiên, LTS không thay thế công việc cập nhật bảo mật. Phạm vi hỗ trợ cụ thể còn phụ thuộc bản phát hành, gói phần mềm và chế độ hỗ trợ đang áp dụng; cần xác minh các thông tin này khi lập kế hoạch vận hành thực tế.

### 4.3. Quản trị từ xa và ranh giới mạng

Máy chủ thường được quản trị qua SSH. Khả năng kết nối phụ thuộc đồng thời vào nhiều lớp: địa chỉ IP, định tuyến, dịch vụ SSH, tài khoản, khóa xác thực và quy tắc cho phép lưu lượng.

Một ứng dụng đang chạy không có nghĩa ứng dụng đã truy cập được từ bên ngoài. Nó có thể chỉ lắng nghe trên địa chỉ loopback, bị tường lửa chặn hoặc chưa có đường mạng phù hợp. Ngược lại, mở một cổng ra mạng cũng không chứng minh ứng dụng đang hoạt động đúng.

Do đó, khi chẩn đoán cần tách câu hỏi “dịch vụ có chạy không?” khỏi “máy khách có đến được dịch vụ không?”. Hai câu hỏi liên quan nhưng cần các bằng chứng khác nhau.

## 5. Linux trong hạ tầng đám mây

Đám mây là cách cung cấp và vận hành tài nguyên qua các dịch vụ và cơ chế tự động hóa. Linux thường làm hệ điều hành bên trong máy ảo hoặc làm nền tảng chạy container. Việc máy nằm ở trung tâm dữ liệu của nhà cung cấp không làm mất đi những khái niệm về tiến trình, quyền tệp, bộ nhớ và nhật ký.

### 5.1. Máy ảo trên đám mây

Khi tạo một máy ảo từ ảnh Ubuntu, người quản trị nhận được một hệ thống có CPU ảo, bộ nhớ, thiết bị lưu trữ và giao diện mạng ảo. Nhân Linux của máy ảo quản lý môi trường hệ điều hành bên trong máy đó.

Nhà cung cấp quản lý hạ tầng vật lý và lớp dịch vụ theo phạm vi sản phẩm; người dùng dịch vụ máy ảo thường vẫn phải quản lý hệ điều hành khách, bản vá, tài khoản, cấu hình ứng dụng và dữ liệu của mình. Trách nhiệm chính xác phải được xác định theo từng dịch vụ, vì dịch vụ máy ảo và dịch vụ cơ sở dữ liệu được quản lý có phạm vi rất khác nhau.

```text
Ứng dụng và dữ liệu của bạn
            |
   Ubuntu trong máy ảo
            |
    Lớp ảo hóa của hạ tầng
            |
        Máy chủ vật lý
```

Đăng nhập được vào máy ảo không chứng minh dữ liệu đã có bản sao lưu. Tương tự, có một máy ảo đang chạy không đồng nghĩa ứng dụng có khả năng chịu lỗi khi máy đó hoặc một vùng hạ tầng ngừng hoạt động.

### 5.2. Container và Linux

Container đóng gói ứng dụng cùng nhiều thành phần không gian người dùng cần thiết để chạy ứng dụng. Với container Linux thông thường, các container dùng chung nhân Linux của hệ thống chủ thay vì mỗi container có một nhân riêng như một máy ảo độc lập.

Cơ chế cô lập tiến trình và tài nguyên giúp ứng dụng có môi trường chạy được kiểm soát hơn, nhưng không xóa bỏ phụ thuộc vào nhân, kiến trúc CPU, mạng và lưu trữ bên dưới. Khi chạy container Linux trên một hệ điều hành không dùng nhân Linux, giải pháp triển khai có thể cung cấp một máy ảo Linux trung gian.

| Đặc điểm | Máy ảo | Container Linux thông thường |
|---|---|---|
| Nhân hệ điều hành | Mỗi máy ảo chạy nhân của hệ điều hành khách | Dùng chung nhân Linux của hệ thống chủ |
| Phạm vi đóng gói | Một môi trường hệ điều hành khách | Ứng dụng và các phụ thuộc không gian người dùng |
| Điều cần quản trị | Hệ điều hành khách, dịch vụ và dữ liệu | Ảnh container, tiến trình, cấu hình, dữ liệu và hệ thống chủ |
| Dữ liệu cần giữ lâu dài | Phải thiết kế lưu trữ và sao lưu | Phải thiết kế lưu trữ và sao lưu, không phụ thuộc vào vòng đời tiến trình container |

Máy ảo và container có thể kết hợp: một máy ảo Ubuntu trên đám mây có thể chạy nhiều container. Khi có lỗi, cần biết mình đang kiểm tra lớp nào để tránh nhầm nhật ký của ứng dụng với tình trạng của máy chủ.

### 5.3. Tự động hóa và vòng đời tài nguyên

Trong đám mây, máy ảo có thể được tạo lại từ ảnh và cấu hình. Điều này làm tăng giá trị của việc ghi lại trạng thái mong muốn, tự động hóa cài đặt và tách dữ liệu cần lưu giữ khỏi những thành phần có thể tái tạo.

Tuy nhiên, khả năng tạo lại máy không đồng nghĩa có thể tự động khôi phục toàn bộ ứng dụng. Một tệp người quản trị chỉ sửa thủ công trên máy cũ có thể không xuất hiện trên máy mới. Dữ liệu nằm trên loại đĩa không giữ lại sau khi xóa tài nguyên có thể mất theo vòng đời của tài nguyên đó. Cần hiểu đặc tính lưu trữ cụ thể trước khi dựa vào nó.

## 6. So sánh ưu tiên giữa ba môi trường

| Tiêu chí | Máy trạm | Máy chủ | Hạ tầng đám mây |
|---|---|---|---|
| Người hoặc hệ thống sử dụng chính | Người làm việc trực tiếp | Máy khách và ứng dụng khác | Ứng dụng và hệ thống dùng tài nguyên được cấp phát |
| Giao tiếp thường gặp | Giao diện đồ họa và terminal | SSH, công cụ quản trị, hệ thống giám sát | API, công cụ tự động hóa, SSH khi cần |
| Ưu tiên nổi bật | Thiết bị, ứng dụng, trải nghiệm sử dụng | Tính sẵn sàng, dữ liệu, quyền truy cập | Tự động hóa, vòng đời tài nguyên, chi phí và khả năng phục hồi |
| Khi thay đổi mạng | Có thể mất kết nối phiên làm việc cá nhân | Có thể làm mất đường quản trị và gián đoạn dịch vụ | Cần xét cả mạng trong máy và quy tắc của hạ tầng |
| Khi hệ thống bị lỗi | Công việc của người dùng bị ảnh hưởng | Nhiều máy khách hoặc quy trình có thể bị ảnh hưởng | Có thể cần thay thế tài nguyên và nối lại dữ liệu, cấu hình |

Các cột là những góc nhìn ưu tiên, không phải ba loại tách biệt hoàn toàn. Một máy ảo Ubuntu trên đám mây đang chạy web đồng thời là máy chủ. Một máy trạm có thể chứa máy ảo thực hành. Vai trò do cách sử dụng quyết định; vị trí đặt máy và cách cấp phát tài nguyên bổ sung thêm các ràng buộc vận hành.

## 7. Khảo sát một môi trường Ubuntu

Phần thực hành này chỉ đọc thông tin hệ thống. Có thể thực hiện trên máy Ubuntu có sẵn hoặc một máy ảo dùng cho học tập. Không cần cài thêm phần mềm nếu những lệnh tương ứng đã có trong môi trường.

### 7.1. Nhận diện bản phân phối và nhân đang chạy

```bash
cat /etc/os-release
uname -r
```

`/etc/os-release` mô tả bản phân phối. `uname -r` cho biết phiên bản nhân đang chạy. Hai kết quả trả lời hai câu hỏi khác nhau: bạn đang dùng bản phân phối nào và hệ thống hiện sử dụng nhân nào.

Đừng suy bản phát hành Ubuntu chỉ từ chuỗi phiên bản nhân. Bản phân phối có thể cung cấp nhiều nhánh nhân, và sau một lần cài cập nhật, nhân đang chạy chưa chắc đã là nhân mới vừa được cài nếu hệ thống chưa khởi động lại.

### 7.2. Quan sát tài nguyên và môi trường

```bash
hostnamectl
free -h
df -h
ip -brief address
```

- `hostnamectl` trình bày một số thông tin nhận diện máy; khả năng hiển thị tùy môi trường.
- `free -h` giúp quan sát bộ nhớ. Phần bộ nhớ khả dụng có ý nghĩa hơn việc chỉ nhìn cột còn trống, vì Linux sử dụng một phần bộ nhớ để làm bộ đệm và bộ nhớ đệm.
- `df -h` trình bày dung lượng của các hệ thống tệp đã gắn. Kết quả này không phải tổng kích thước tất cả đĩa vật lý.
- `ip -brief address` cho biết các giao diện và địa chỉ mạng. Địa chỉ trên giao diện không đủ để kết luận máy có thể được truy cập từ Internet.

Không cần công khai toàn bộ kết quả. Tên máy, địa chỉ mạng và cấu hình hạ tầng có thể là thông tin nội bộ.

### 7.3. Quan sát dịch vụ và cổng mạng

Trên một máy Ubuntu khởi động với systemd:

```bash
systemctl list-units --type=service --state=running --no-pager
ss -lnt
```

Lệnh đầu liệt kê các đơn vị dịch vụ đang chạy theo bộ lọc đã chọn. Lệnh thứ hai liệt kê các socket TCP đang lắng nghe trong không gian mạng hiện tại. Nó không kiểm tra khả năng truy cập từ một máy khác và không hiển thị các socket UDP theo bộ tùy chọn này.

Nếu thực hành trong container tối giản hoặc môi trường không khởi động với systemd, `systemctl` có thể không hoạt động. Đây là một đặc điểm của môi trường cần ghi nhận, không phải bằng chứng rằng nhân Linux đã lỗi.

Ghi lại ba nhận xét bằng lời của bạn: máy đang phục vụ ai, có dịch vụ nào cần tiếp tục chạy khi bạn đăng xuất, và dữ liệu nào phải còn sau khi môi trường được tạo lại. Các câu trả lời này giúp xác định vai trò vận hành rõ hơn việc chỉ nhìn tên bản phân phối.

## 8. Tình huống luyện tập

Một nhóm ba người phát triển website nội bộ. Nhóm có:

- Một máy tính cá nhân cài Ubuntu Desktop để viết mã và kiểm thử.
- Một máy ảo Ubuntu dùng để chạy website cho đồng nghiệp truy cập.
- Dữ liệu người dùng được ứng dụng ghi lên một ổ lưu trữ đã gắn vào máy ảo.
- Một quy trình tạo máy ảo mới từ ảnh gốc, nhưng các thay đổi cấu hình ứng dụng hiện được thực hiện bằng tay.

Hãy tự trả lời trước khi đọc phần đối chiếu:

1. Máy nào đóng vai trò máy trạm, máy nào đóng vai trò máy chủ? Việc thuê máy ảo từ đám mây có thay đổi vai trò đó không?
2. Nếu website chạy trên máy trạm nhưng không truy cập được trên máy ảo, cần kiểm tra những nhóm nguyên nhân nào?
3. Nếu tạo lại máy ảo từ ảnh gốc, những yếu tố nào chưa được bảo đảm phục hồi?
4. Có thể khẳng định dữ liệu đã an toàn chỉ vì được ghi lên một ổ đã gắn hay không?

### Tự đối chiếu

1. Máy cá nhân là máy trạm; máy ảo cung cấp website là máy chủ. Nếu máy ảo nằm trong đám mây, nó vẫn là máy chủ và đồng thời chịu các ràng buộc của hạ tầng đám mây.
2. Cần kiểm tra tiến trình hoặc dịch vụ, phụ thuộc ứng dụng, cấu hình, quyền truy cập dữ liệu, địa chỉ và cổng lắng nghe, cùng đường mạng và các lớp tường lửa liên quan. Chưa đủ dữ kiện để chọn một nguyên nhân duy nhất.
3. Những cấu hình chỉ sửa bằng tay có thể không được khôi phục. Cần xem xét cả phiên bản ứng dụng, thông tin kết nối dữ liệu, quyền truy cập, dữ liệu cần giữ và cách đưa máy mới vào phục vụ. Tạo lại được hệ điều hành không đồng nghĩa khôi phục được dịch vụ.
4. Chưa thể khẳng định. Cần biết đặc tính vòng đời của ổ, chính sách sao lưu, nơi lưu bản sao và kết quả thử khôi phục. Một ổ lưu trữ đang hoạt động không thay thế một bản sao lưu đã được kiểm chứng.

## 9. Những nhầm lẫn cần tránh

**“Máy chủ Linux bắt buộc không có giao diện đồ họa.”** Vai trò máy chủ do dịch vụ mà nó cung cấp quyết định. Giao diện đồ họa là lựa chọn triển khai; nhiều máy chủ không cài vì không cần cho công việc vận hành.

**“Đã đưa lên đám mây thì nhà cung cấp quản trị mọi thứ.”** Mức trách nhiệm thay đổi theo dịch vụ. Với máy ảo, hệ điều hành khách và ứng dụng thường vẫn cần được người sử dụng quản trị.

**“Container là một máy ảo nhỏ.”** Cách nói này che khuất sự khác biệt về nhân và ranh giới cô lập. Container Linux thông thường chia sẻ nhân của hệ thống chủ; điều đó ảnh hưởng đến cách chẩn đoán và cập nhật.

**“Dịch vụ đang chạy nghĩa là người dùng truy cập được.”** Trạng thái tiến trình chỉ là một lớp bằng chứng. Cần kiểm tra cả ứng dụng, cổng lắng nghe, đường mạng và kết quả từ phía máy khách.

**“Ubuntu LTS có thể để nguyên nhiều năm.”** Chọn LTS vẫn cần kế hoạch cập nhật và nâng cấp. Một phiên bản được hỗ trợ không khiến mọi thành phần cài thêm tự động được duy trì theo cùng điều kiện.

## 10. Liên hệ với các thao tác quản trị tiếp theo

Hiểu vai trò hệ thống giúp đặt đúng câu hỏi trước mỗi thao tác. Khi chọn bản phân phối, hãy đối chiếu với phần cứng, ứng dụng và khả năng hỗ trợ cần thiết. Khi cài gói bằng APT hoặc Snap, hãy xác định mục đích, nguồn phần mềm và cách cập nhật. Khi sửa mạng bằng Netplan, hãy xét ảnh hưởng đến đường quản trị và dịch vụ. Khi quản lý nhân hoặc nâng cấp Ubuntu LTS, hãy xem xét khả năng tương thích, thời điểm khởi động lại và cách phục hồi.

Các thao tác này dùng chung nền tảng Linux, nhưng cách áp dụng phải phù hợp với vai trò của máy. Một thay đổi thành công cần được xác nhận bằng kết quả phục vụ công việc: người dùng tiếp tục làm việc, dịch vụ đáp ứng được yêu cầu và dữ liệu vẫn có thể khôi phục khi cần.