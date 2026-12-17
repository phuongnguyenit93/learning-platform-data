# Xác định dữ liệu cần sao lưu, RPO, RTO và chính sách lưu giữ

Một bản sao lưu có ích khi nó giúp phục hồi đúng dữ liệu, về đúng thời điểm và trong thời gian chấp nhận được. Có một tệp nén lớn hoặc một tác vụ chạy thành công mỗi đêm chưa chứng minh được ba điều đó.

Trong quản trị Linux với Ubuntu làm môi trường thực hành, cần thiết kế chính sách trước khi chọn công cụ. Bài này tập trung vào phạm vi dữ liệu, mục tiêu phục hồi và lịch sử cần giữ; không phải hướng dẫn phục hồi toàn bộ máy hay triển khai một hệ thống sao lưu sản xuất.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Lập danh mục dữ liệu không thể tái tạo và các thành phần cần để dựng lại dịch vụ Ubuntu.
- Phân biệt RPO, RTO, lịch chạy sao lưu và thời hạn lưu giữ.
- Chuyển yêu cầu nghiệp vụ thành một chính sách có tiêu chí kiểm chứng.
- Nhận ra các điểm yếu như bỏ sót volume, sao chép cơ sở dữ liệu đang ghi, thiếu khóa giải mã hoặc giữ bản sao cùng miền sự cố.
- Thực hiện một phép phục hồi tệp mẫu vào thư mục riêng mà không đụng đến dữ liệu thật.

Các ví dụ đều giả định bạn sở hữu hệ thống hoặc được phép quản trị, sao lưu và phục hồi dữ liệu liên quan. Chỉ đưa dữ liệu thuộc phạm vi được phép vào bản sao lưu.

## 1. Bắt đầu từ dịch vụ, không bắt đầu từ lệnh sao chép

Trước khi hỏi “dùng công cụ nào?”, hãy trả lời:

1. **Dịch vụ nào cần phục hồi?** Ví dụ: máy trạm làm việc, máy chủ tài liệu, website có người dùng tải tệp.
2. **Mất những dữ liệu nào sẽ gây thiệt hại?** Tài liệu chưa đẩy lên kho mã, tệp khách hàng, giao dịch hoặc cấu hình chỉ tồn tại trên máy.
3. **Có thể chấp nhận mất bao nhiêu thay đổi gần nhất?**
4. **Dịch vụ có thể ngừng bao lâu?**
5. **Cần tìm lại phiên bản cũ đến mức nào?** Xóa nhầm được phát hiện ngay khác với sửa sai được phát hiện sau nhiều tuần.
6. **Ai có quyền xác nhận phục hồi đã đạt?**

Người phụ trách nghiệp vụ quyết định mức mất dữ liệu và thời gian gián đoạn có thể chấp nhận. Quản trị viên đánh giá tính khả thi, chi phí và bằng chứng thử nghiệm. Không tự đặt một mục tiêu rất thấp chỉ vì nó trông an toàn.

Đầu ra là một danh mục và một chính sách. Ubuntu cũng đặt các câu hỏi nền tảng của kế hoạch sao lưu vào bốn nhóm: sao lưu gì, thường xuyên đến đâu, lưu ở đâu và phục hồi thế nào. [Ubuntu Server: Backups and version control](https://ubuntu.com/server/docs/how-to/backups/)

## 2. Xác định dữ liệu cần sao lưu trên Ubuntu

### 2.1. Phân loại theo khả năng tái tạo

| Nhóm | Câu hỏi cần trả lời | Hướng xử lý |
| --- | --- | --- |
| Dữ liệu gốc, khó hoặc không thể tái tạo | Có nguồn chính thức nào khác còn đầy đủ không? | Ưu tiên bảo vệ và thử phục hồi |
| Cấu hình, mã triển khai và thông tin dựng lại | Có thể dựng lại cùng hành vi trên máy mới không? | Sao lưu hoặc quản lý phiên bản, đồng thời bảo vệ bản sao độc lập |
| Trạng thái của ứng dụng | Mất trạng thái này có làm sai nghiệp vụ không? | Xác định cách chụp nhất quán theo ứng dụng |
| Dữ liệu có thể sinh lại | Tạo lại mất bao lâu, có vượt RTO không? | Có thể loại trừ nếu đã kiểm chứng |
| Dữ liệu tạm, tài nguyên ảo của hệ thống | Đây có phải dữ liệu bền vững cần khôi phục không? | Thường không đưa vào sao lưu tệp thông thường |

“Có thể tải lại” không đồng nghĩa “không cần quan tâm”. Nếu kho gói, kho mã hoặc nơi lưu bản dựng không truy cập được lúc xảy ra sự cố, thời gian dựng lại có thể tăng mạnh.

### 2.2. Danh mục khảo sát theo vị trí thực tế

Bảng sau là danh sách gợi ý khảo sát, không phải danh sách đường dẫn bắt buộc sao lưu nguyên khối:

| Vị trí hoặc thành phần | Nội dung cần xem xét | Điểm dễ bỏ sót |
| --- | --- | --- |
| Thư mục làm việc trong `/home` | Tài liệu, mã chưa đồng bộ, tệp cấu hình người dùng cần thiết | Tệp ẩn; dữ liệu nằm ngoài thư mục quen thuộc |
| `/srv`, thư mục dữ liệu riêng của ứng dụng | Tệp tải lên, kho tài liệu, nội dung do người dùng tạo | Đường dẫn thật có thể là mount hoặc volume khác |
| Các phần liên quan trong `/etc` | Cấu hình ứng dụng, dịch vụ, mạng và lưu trữ | Tệp có thể chứa mật khẩu hoặc khóa riêng |
| `/var/lib` và các volume bền vững | Trạng thái ứng dụng, cơ sở dữ liệu, dữ liệu container | Không sao chép tùy tiện cơ sở dữ liệu đang hoạt động |
| `/opt`, `/usr/local` nếu có cài đặt riêng | Chương trình tự triển khai, script vận hành | Phân biệt phần tải lại được với phần đã tùy biến |
| Dữ liệu ứng dụng Snap | Xác định đúng nơi ứng dụng đang lưu dữ liệu | Không suy rằng danh sách Snap đã cài là bản sao dữ liệu |
| Nhật ký có giá trị vận hành hoặc kiểm toán | Phạm vi và lịch sử cần lưu | Log có thể chứa thông tin cá nhân; không giữ vô hạn |
| Thông tin dựng lại máy | Phiên bản Ubuntu, kiến trúc, phiên bản phần mềm, bố trí đĩa, tài khoản dịch vụ | Cần cả quyền truy cập kho gói, bản dựng và tài liệu phục hồi |
| Khóa, chứng thư và thông tin truy cập cần thiết | Cách cấp lại hoặc phục hồi qua kênh an toàn | Không đặt khóa giải mã duy nhất trong chính bản sao đã mã hóa |

Đối với cấu hình mạng Netplan hoặc cấu hình gắn đĩa, bản sao cấu hình là tài liệu tham khảo quan trọng. Khi dựng máy mới, vẫn phải kiểm tra tên interface, địa chỉ, UUID và môi trường đích. Không ghi đè cấu hình mạng của máy phục hồi một cách máy móc.

Với máy trạm, dữ liệu trong thư mục cá nhân có thể quan trọng nhất. Với máy chủ, phần không thể tái tạo thường nằm trong trạng thái dịch vụ, cơ sở dữ liệu và các volume dữ liệu. Một chính sách chỉ sao lưu `/home` không thể áp dụng mặc định cho cả hai.

### 2.3. Kiểm tra mount, liên kết và dữ liệu bên ngoài máy

Tên thư mục không cho biết đầy đủ nơi dữ liệu thực sự nằm. Khi khảo sát, cần xác định:

- Thư mục nào là filesystem riêng, ổ gắn ngoài hoặc chia sẻ mạng.
- Công cụ sẽ đi qua mount hay chỉ sao lưu một filesystem.
- Với liên kết tượng trưng, công cụ lưu liên kết hay nội dung đích.
- Dữ liệu container có nằm trong volume bền vững, thay vì chỉ trong lớp ghi tạm.
- Ứng dụng có lưu tệp trong dịch vụ lưu trữ bên ngoài máy hay không.
- Danh mục sao lưu có tự bao gồm kho sao lưu của chính nó hay không.

Ví dụ: chính sách yêu cầu bảo vệ tệp dưới `/srv/portal/uploads`, nhưng đường dẫn này là một mount riêng. Nếu cấu hình sao lưu chỉ đọc filesystem gốc, tác vụ vẫn có thể báo thành công trong khi toàn bộ tệp tải lên bị bỏ qua.

Một lỗi khác là ổ đích sao lưu chưa được gắn, nhưng script vẫn ghi vào thư mục trống tại điểm gắn trên đĩa hệ thống. Vì vậy, chính sách thực thi phải có điều kiện kiểm tra đúng nơi lưu trữ trước khi ghi.

### 2.4. Ghi rõ những gì không sao lưu

Trong sao lưu tệp thông thường, không thu gom nguyên trạng các cây tài nguyên ảo như `/proc`, `/sys`, `/dev`, hay trạng thái chạy tạm trong `/run`. Bộ nhớ đệm, thư mục tạm và dữ liệu có thể dựng lại cũng thường là ứng viên loại trừ.

Tuy nhiên, mỗi loại trừ cần có lý do:

> Loại trừ bộ nhớ đệm của ứng dụng vì có thể tạo lại từ cơ sở dữ liệu và tệp gốc; thời gian tạo lại đã được tính vào kế hoạch phục hồi.

Không viết “loại trừ `/var` vì đó chỉ là log”. Đây có thể là nơi chứa dữ liệu bền vững quan trọng. Cũng không sao lưu toàn bộ `/` để tránh suy nghĩ về phạm vi: cách đó dễ thu cả dữ liệu nhạy cảm không cần thiết, mount ngoài dự kiến và bản sao lưu lồng nhau.

## 3. Sao lưu đủ tệp chưa chắc có dữ liệu phục hồi được

### 3.1. Tính nhất quán của ứng dụng

Một ứng dụng đang ghi nhiều tệp có thể thay đổi dữ liệu trong khi công cụ đang đọc. Từng tệp có thể sao chép thành công, nhưng bộ tệp lại không thuộc cùng một trạng thái hợp lệ.

Với cơ sở dữ liệu, cần dùng cách sao lưu được hệ quản trị hỗ trợ. Không mặc định rằng nén trực tiếp thư mục dữ liệu đang chạy là bản sao hợp lệ. Tài liệu PostgreSQL phân biệt sao chép filesystem khi máy chủ đã dừng, snapshot nhất quán và các cơ chế sao lưu có phối hợp; việc sao chép rời các tệp trong lúc đang ghi không thay thế các cơ chế này. [PostgreSQL 16: File System Level Backup](https://www.postgresql.org/docs/16/backup-file.html)

Chính sách phải ghi phương pháp hoặc yêu cầu nhất quán, không chỉ ghi đường dẫn.

### 3.2. Tính nhất quán giữa nhiều thành phần

Ví dụ một bản ghi trong cơ sở dữ liệu tham chiếu đến một tệp tải lên. Nếu phục hồi cơ sở dữ liệu mới hơn nhưng thư mục tải lên cũ hơn, dịch vụ có thể xuất hiện tài liệu không mở được.

Cần xác định **bộ phục hồi** gồm:

- Dữ liệu ứng dụng liên quan.
- Cấu hình và phiên bản phần mềm tương thích.
- Các tệp đính kèm hoặc đối tượng bên ngoài.
- Metadata cần thiết: chủ sở hữu, UID/GID, quyền truy cập, ACL hoặc thuộc tính mở rộng nếu ứng dụng phụ thuộc.
- Các thành phần trung gian mà phương pháp phục hồi yêu cầu.

Điểm phục hồi của dịch vụ phải là trạng thái tương thích của cả bộ. Hai tác vụ sao lưu có dấu “thành công” riêng không tự chứng minh điều này.

## 4. RPO: có thể mất bao nhiêu thay đổi gần nhất?

**RPO — Recovery Point Objective** là mục tiêu về điểm thời gian mà dữ liệu phải được phục hồi sau gián đoạn. Trong vận hành, thường diễn đạt bằng khoảng thời gian mất dữ liệu tối đa có thể chấp nhận, chẳng hạn 30 phút. [NIST CSRC: Recovery Point Objective](https://csrc.nist.gov/glossary/term/recovery_point_objective)

RPO 30 phút không có nghĩa “phục hồi xong trong 30 phút”. Nó trả lời câu hỏi: nếu gặp sự cố, dữ liệu phục hồi được phép cũ đến mức nào?

Để kiểm tra một tình huống, dùng:

```text
Tuổi của điểm phục hồi tại sự cố
    = thời điểm xảy ra sự cố
    - thời điểm dữ liệu mà điểm phục hồi hợp lệ đại diện

Đạt mục tiêu cho tình huống đó nếu:
    tuổi của điểm phục hồi <= RPO đã thỏa thuận
```

“Điểm phục hồi hợp lệ” phải còn truy cập được trong loại sự cố đang xét, đủ thành phần và có thể phục hồi. Không tính một bản đang sao chép dở hoặc một snapshot đã mất cùng ổ nguồn.

### 4.1. Lịch chạy không tự bằng RPO

Giả sử:

- Mỗi 30 phút bắt đầu tạo một bản sao.
- Bản sao phản ánh dữ liệu tại lúc bắt đầu.
- Cần thêm 12 phút để hoàn tất và có mặt tại kho phục hồi.

Ngay trước khi bản mới sẵn sàng, bản khả dụng trước đó có thể cũ gần 42 phút. Do đó, lịch “30 phút một lần” chưa bảo đảm RPO 30 phút.

Trong mô hình đơn giản với các lần chụp cách đều và tất cả tác vụ thành công:

```text
Tuổi lớn nhất xấp xỉ của điểm phục hồi khả dụng
    <= khoảng cách giữa hai điểm chụp
       + độ trễ để bản mới đủ điều kiện phục hồi
```

Độ trễ cần tính cả bước nhất quán ứng dụng, tạo bản sao, chuyển đến kho cần dùng và kiểm tra cần thiết để công nhận bản sao. Nếu điểm thời gian được công cụ xác định khác giả định trên, phải tính lại theo cơ chế thực tế.

Khi tác vụ lỗi hoặc kết nối bị gián đoạn, giới hạn này không còn bảo đảm. Cần theo dõi **tuổi của điểm phục hồi hợp lệ mới nhất**, thay vì chỉ đếm số lần lịch đã kích hoạt.

### 4.2. RPO phụ thuộc loại sự cố

- Bản sao trên ổ riêng có thể còn khi hỏng ổ dữ liệu.
- Bản sao đó có thể không còn khi mất cả máy.
- Bản sao trên cùng tài khoản quản trị có thể không còn khi quyền quản trị bị chiếm.
- Bản đồng bộ mới nhất có thể đã chứa chính lỗi xóa hoặc sửa nhầm.

Vì vậy, cần ghi RPO gắn với kịch bản: mất máy, mất địa điểm hoặc lỗi dữ liệu được phát hiện muộn. Không hứa RPO 0 chỉ vì có đồng bộ thời gian thực.

## 5. RTO: mất bao lâu để dịch vụ dùng lại được?

**RTO — Recovery Time Objective** là mục tiêu thời gian dành cho việc phục hồi hệ thống hoặc thành phần, gắn với tác động của gián đoạn. [NIST CSRC: Recovery Time Objective](https://csrc.nist.gov/glossary/term/recovery_time_objective)

Để tránh tranh luận khi đo, chính sách phải định nghĩa rõ thời điểm bắt đầu và kết thúc. Trong ví dụ của bài, dùng quy ước đầu cuối chặt hơn: **tính từ lúc dịch vụ ngừng hoạt động đến khi người phụ trách xác nhận chức năng thiết yếu hoạt động trở lại**, bao gồm cả phát hiện và kích hoạt quy trình.

Các phần cần đưa vào ngân sách thời gian:

1. Phát hiện, đánh giá và quyết định phục hồi.
2. Lấy được tài khoản, khóa giải mã và bản sao phù hợp.
3. Chuẩn bị máy, đĩa và kết nối.
4. Truyền, giải mã, giải nén, ghi dữ liệu và thực hiện bước phục hồi của ứng dụng.
5. Khôi phục cấu hình, quyền và phụ thuộc.
6. Kiểm tra tính đúng đắn bằng thao tác nghiệp vụ.
7. Chuyển người dùng sang dịch vụ phục hồi.

Một bản sao ở xa có thể giảm rủi ro mất dữ liệu nhưng tăng thời gian tải về. Một chuỗi sao lưu tăng dần dài có thể tiết kiệm dung lượng nhưng kéo dài phục hồi. Cần đánh giá cả RPO và RTO, không tối ưu riêng lịch sao lưu.

**Tiêu chí kết thúc không nên chỉ là “máy đã khởi động”.** Với dịch vụ tài liệu, có thể cần đăng nhập được, thấy danh sách đúng, mở được tệp mẫu và tạo được một tài liệu mới trong môi trường thử.

## 6. Chính sách lưu giữ: cần giữ lịch sử đến đâu?

**Retention** là quy tắc quyết định những điểm phục hồi nào được giữ và khi nào được phép loại bỏ. Nó trả lời câu hỏi khác với RPO và RTO:

| Khái niệm | Câu hỏi |
| --- | --- |
| RPO | Cho phép mất tối đa bao nhiêu thay đổi gần nhất trong kịch bản đã xác định? |
| RTO | Cần bao lâu để dịch vụ đạt trạng thái sử dụng đã thỏa thuận? |
| Lưu giữ | Cần còn những phiên bản nào trong quá khứ và trong bao lâu? |
| Lịch sao lưu | Khi nào tạo hoặc cập nhật các điểm phục hồi? |

Sao lưu rất thường xuyên nhưng chỉ giữ 24 giờ không giúp tìm lại tệp đã bị xóa 10 ngày trước. Giữ lịch sử một năm nhưng chỉ sao lưu mỗi tuần cũng không đáp ứng mục tiêu mất tối đa 30 phút dữ liệu khi mất máy.

### 6.1. Thiết kế các tầng lịch sử

Một chính sách minh họa có thể giữ:

| Tầng | Quy tắc giữ điểm phục hồi | Mục đích |
| --- | --- | --- |
| Ngắn hạn | Các điểm mỗi 15 phút trong 48 giờ gần nhất | Sai sót vừa xảy ra, phục hồi chi tiết |
| Hằng ngày | Một điểm thành công mỗi ngày trong 30 ngày | Phát hiện lỗi muộn trong vài tuần |
| Hằng tuần | Một điểm thành công mỗi tuần trong 8 tuần | Tra cứu lịch sử thưa hơn |
| Hằng tháng | Một điểm thành công mỗi tháng trong 12 tháng | Nhu cầu lịch sử dài hạn đã được chấp thuận |

Đây là số liệu minh họa, không phải chuẩn bắt buộc cho Linux. Một điểm có thể đồng thời thuộc tầng ngày, tuần và tháng; không nhất thiết tạo ba bản riêng. Cần quy định múi giờ và cách chọn đại diện, ví dụ điểm thành công cuối cùng của ngày theo giờ Việt Nam.

Phải phân biệt “giữ 30 điểm” với “có lịch sử đủ 30 ngày”. Nếu ba ngày không tạo được bản nào, giữ 30 điểm không có nghĩa mỗi ngày đều có một điểm. Tương tự, giữ một điểm mỗi tháng không cho phép phục hồi đến bất kỳ ngày nào của tháng đó.

### 6.2. Không phá chuỗi phục hồi khi dọn bản cũ

Với sao lưu tăng dần hoặc phục hồi theo nhật ký, một điểm phục hồi có thể phụ thuộc vào bản nền và các thành phần trung gian. Một thành phần cũ hơn thời hạn hiển thị vẫn có thể cần cho điểm mới hơn.

Quy tắc an toàn:

- Dọn theo cơ chế hiểu phụ thuộc của công cụ sao lưu.
- Không xóa thủ công chỉ dựa trên tuổi tệp trong kho.
- Không loại bỏ bộ còn cần để phục hồi bất kỳ điểm đang được giữ.
- Không coi bản mới chưa kiểm chứng là lý do xóa bản tốt cuối cùng.
- Duy trì khóa và metadata cần đọc bản sao trong suốt thời hạn của nó.

### 6.3. Lưu giữ dài hơn có cả chi phí và rủi ro

Cần tính dung lượng, phí lưu trữ và lấy dữ liệu, thời gian phục hồi, đồng thời giới hạn người có quyền đọc bản sao. Dữ liệu đã bị xóa khỏi hệ thống chính có thể vẫn tồn tại trong lịch sử sao lưu.

Chính sách phải xác định cách xử lý yêu cầu xóa, ngoại lệ giữ lại và dữ liệu nhạy cảm theo yêu cầu áp dụng cho tổ chức. Không tự chọn thời hạn pháp lý chung cho mọi loại dữ liệu. Sao lưu phục vụ phục hồi cũng không tự thay thế một hệ thống lưu trữ hồ sơ dài hạn có yêu cầu tra cứu riêng.

## 7. Bản sao phải sống sót qua sự cố cần phòng ngừa

Phân biệt các lớp bảo vệ:

- **RAID** hỗ trợ tính sẵn sàng trước một số lỗi phần cứng, không tạo lịch sử để quay lại trước khi xóa nhầm.
- **Snapshot cục bộ** thuận tiện để quay lui nhanh, nhưng có thể mất cùng thiết bị hoặc quyền quản trị.
- **Đồng bộ** giúp các nơi có dữ liệu tương tự, nhưng có thể truyền cả thao tác xóa.
- **Sao lưu có phiên bản và độc lập** cung cấp các điểm phục hồi còn tồn tại khi nguồn gặp sự cố tương ứng.

Có thể dùng nguyên tắc 3-2-1 như điểm khởi đầu thiết kế: ba bản dữ liệu tính cả bản đang làm việc, hai loại phương tiện và một bản ngoài địa điểm. Tuy nhiên, đếm số bản không đủ: cần xét chung nguồn điện, cùng nơi đặt máy, cùng tài khoản quản trị và quyền xóa.

Một bản ngoài địa điểm nhưng luôn bị máy nguồn có quyền xóa mọi phiên bản vẫn có điểm yếu. Tùy rủi ro, cân nhắc bản ngoại tuyến hoặc lưu trữ có cơ chế ngăn sửa/xóa trong thời hạn bảo vệ. Hai cơ chế này không đồng nghĩa với nhau.

CISA khuyến nghị duy trì bản sao dữ liệu quan trọng ở trạng thái ngoại tuyến, có mã hóa và kiểm tra định kỳ khả năng sử dụng, tính toàn vẹn khi phục hồi. [CISA: StopRansomware Guide](https://www.cisa.gov/sites/default/files/2025-03/StopRansomware-Guide%20508.pdf)

Chính sách cũng phải bảo đảm:

- Người phục hồi có thể lấy khóa mà không phụ thuộc duy nhất vào máy đã mất.
- Quyền tạo bản sao không mặc định đi kèm quyền xóa toàn bộ lịch sử.
- Quyền truy cập kho, cơ chế phục hồi tài khoản và mã hóa được kiểm tra trước sự cố.
- Khóa và thông tin truy cập không xuất hiện trong log hoặc tài liệu công khai.

## 8. Ví dụ xuyên suốt: lập chính sách cho máy chủ tài liệu Ubuntu

### 8.1. Dữ kiện và giả định

Một đơn vị vận hành cổng tài liệu nội bộ trên một máy chủ Ubuntu LTS:

- Tệp người dùng tải lên: **60 GiB**.
- Cơ sở dữ liệu ứng dụng: **20 GiB**.
- Cấu hình nhỏ so với hai nhóm trên, vẫn phải có trong bộ phục hồi.
- Bộ nhớ đệm có thể tạo lại; bản dựng ứng dụng có trong kho riêng được bảo vệ.
- Người phụ trách chấp nhận mất tối đa **30 phút thay đổi** khi mất máy chủ.
- Chức năng thiết yếu phải hoạt động lại trong **120 phút**.
- Xóa nhầm có thể chỉ được báo sau **10 ngày**; cần lịch sử hằng ngày ít nhất 30 ngày.
- Đơn vị chấp thuận thêm lịch sử tuần và tháng như bảng lưu giữ ở phần 6.
- Có nơi dựng máy thay thế và kho sao lưu ở ngoài địa điểm nguồn.

Các số liệu là giả định học tập. Kích thước dữ liệu logic 80 GiB chưa phải kích thước bản sao sau nén hoặc kích thước kho cần mua.

### 8.2. Bảng phạm vi

| Thành phần | Quyết định | Điều kiện phục hồi |
| --- | --- | --- |
| 60 GiB tệp tải lên | Bao gồm | Có đủ tệp mà cơ sở dữ liệu tại điểm chọn đang tham chiếu |
| 20 GiB cơ sở dữ liệu | Bao gồm | Dùng phương pháp nhất quán do hệ quản trị hỗ trợ |
| Cấu hình ứng dụng, dịch vụ và môi trường | Bao gồm có chọn lọc | Tương thích với bản dựng ứng dụng được khôi phục |
| Thông tin phiên bản Ubuntu, gói APT/Snap và bản dựng | Lưu hồ sơ dựng lại | Xác nhận còn lấy được phiên bản cần dùng |
| Metadata quyền truy cập cần thiết | Bao gồm | Chủ sở hữu và quyền đúng trên máy đích |
| Bộ nhớ đệm | Loại trừ có lý do | Thời gian tạo lại không làm vượt RTO |
| Khóa và thông tin truy cập cần thiết | Bảo vệ qua kênh riêng phù hợp | Người được ủy quyền lấy được khi mất máy nguồn |

Đơn vị phục hồi là cả bộ tài liệu và cơ sở dữ liệu tương thích, không phải từng thư mục độc lập.

### 8.3. Kiểm tra RPO bằng một sự cố giả định

Cấu hình ban đầu chạy mỗi 30 phút:

```text
14:00  Chốt dữ liệu của bản A
14:12  Bản A hoàn tất tại kho ngoài địa điểm
14:30  Bản B bắt đầu nhưng không hoàn tất
14:50  Máy chủ nguồn bị mất
```

Giả sử A là bộ hợp lệ mới nhất còn dùng được:

```text
Tuổi điểm phục hồi = 14:50 - 14:00 = 50 phút
50 phút > RPO 30 phút
Kết luận: không đạt
```

Không lấy mốc 14:12 để tính: đó là lúc bản A sẵn sàng, không phải thời điểm dữ liệu A đại diện. Cũng không tính B vì chưa hoàn tất.

**Thiết kế điều chỉnh:** tạo điểm nhất quán mỗi 15 phút, yêu cầu điểm đó có mặt và đủ điều kiện phục hồi tại kho ngoài địa điểm trong tối đa 5 phút. Trong điều kiện tất cả tác vụ thành công, tuổi điểm khả dụng lớn nhất theo mô hình này không quá khoảng 20 phút, còn khoảng đệm trước mục tiêu 30 phút.

Đặt cảnh báo khi tuổi điểm khả dụng vượt 20 phút để có thời gian xử lý trước khi vượt mục tiêu. Cảnh báo không tự sửa được lỗi; việc đáp ứng mục tiêu vẫn phụ thuộc khả năng khắc phục và đường truyền. Nếu không tạo được bộ nhất quán hoặc không đáp ứng độ trễ này, phải thay đổi giải pháp hoặc thống nhất lại mục tiêu, không chỉ đổi con số trên giấy.

### 8.4. Lập ngân sách RTO

| Công việc | Ngân sách giả định |
| --- | ---: |
| Phát hiện và kích hoạt phục hồi | 10 phút |
| Chuẩn bị máy thay thế, đĩa và kết nối | 10 phút |
| Lấy bản sao và phục hồi dữ liệu | 40 phút |
| Áp dụng cấu hình, quyền và phiên bản ứng dụng | 15 phút |
| Kiểm tra dữ liệu và chức năng thiết yếu | 20 phút |
| Chuyển người dùng sang dịch vụ phục hồi | 5 phút |
| **Tổng dự kiến** | **100 phút** |

So với RTO 120 phút, còn **20 phút dự phòng**. Đây mới là ngân sách, chưa phải kết quả thử nghiệm.

Cần đo với đủ 80 GiB dữ liệu và đường truyền thực tế. Không suy từ tốc độ phục hồi một tệp nhỏ rằng có thể khôi phục cả dịch vụ trong 40 phút. Nếu cần chờ cấp máy, chờ lấy khóa hoặc tải bản sao từ tầng lưu trữ chậm, phải đưa thời gian đó vào.

### 8.5. Chọn lưu giữ và ước tính dung lượng

Áp dụng các tầng 15 phút/48 giờ, ngày/30 ngày, tuần/8 tuần và tháng/12 tháng. Kho ngoài địa điểm giữ các điểm đã chuyển thành công theo chính sách; không chỉ giữ bản mới nhất.

Để thấy quy mô chi phí, xét riêng một mô hình đơn giản: **30 bản đầy đủ hằng ngày, mỗi bản 80 GiB, chưa nén, không khử trùng lặp**:

```text
Dung lượng dữ liệu = 30 × 80 GiB = 2.400 GiB
Cộng 25% dự phòng trong ví dụ = 3.000 GiB
```

Con số này chỉ minh họa phần hằng ngày của một kho. Nó chưa cấp đủ cho lịch sử 15 phút, tuần, tháng, cấu hình, metadata hoặc tăng trưởng khác; không dùng nó làm tổng dung lượng cho toàn chính sách.

Nếu dùng sao lưu tăng dần hoặc khử trùng lặp, cần đo lượng dữ liệu thay đổi, khả năng nén và cách công cụ giữ các khối còn tham chiếu. Không lấy số điểm phục hồi nhân đơn giản với dung lượng nguồn, cũng không mặc định “tăng dần luôn rất nhỏ”.

Với lỗi xóa được phát hiện sau 10 ngày, lịch sử hằng ngày có thể cung cấp phiên bản trước khi xóa. Nhưng phục hồi toàn dịch vụ về 10 ngày trước sẽ bỏ các thay đổi hợp lệ sau đó. Cần cân nhắc phục hồi chọn lọc tệp hoặc bản ghi trong môi trường riêng và đối chiếu trước khi đưa lại. Lịch sử dài không tự bảo đảm RPO 30 phút cho mọi dạng hỏng logic được phát hiện muộn.

### 8.6. Thực hành an toàn với một tệp mẫu

Phép thử sau minh họa một phần nhỏ của ví dụ: bản sao chỉ chứa trạng thái tại lúc chụp và phải được thử bằng cách phục hồi. Chạy trong Bash trên Ubuntu bằng tài khoản thường. Không dùng `sudo`, không dùng dữ liệu thật và không thay đường dẫn bằng thư mục hệ thống.

Mỗi lần chạy tạo một thư mục riêng trong thư mục cá nhân. Mã chỉ giải nén kho do chính phép thử vừa tạo vào thư mục trống:

```bash
(
    set -eu
    umask 077

    lab=$(mktemp -d "$HOME/backup-policy-lab.XXXXXX")
    mkdir "$lab/source" "$lab/archive" "$lab/restore"

    printf 'tai-lieu-mau-001\n' > "$lab/source/uploads.txt"
    cp "$lab/source/uploads.txt" "$lab/expected.txt"

    point=$(date -u +%Y%m%dT%H%M%SZ)
    tar -czf "$lab/archive/$point.tgz" -C "$lab/source" uploads.txt
    tar -tzf "$lab/archive/$point.tgz"

    # Thay đổi nguồn sau khi đã chụp bản sao.
    printf 'tai-lieu-mau-002\n' >> "$lab/source/uploads.txt"

    started=$(date +%s)
    tar -xzf "$lab/archive/$point.tgz" -C "$lab/restore"
    cmp "$lab/expected.txt" "$lab/restore/uploads.txt"
    finished=$(date +%s)

    printf 'PASS: tep phuc hoi khop trang thai luc chup.\n'
    printf 'Thoi gian trich xuat va so sanh: %s giay\n' "$((finished - started))"
    printf 'Thu muc bai thuc hanh: %s\n' "$lab"
)
```

Kết quả mong đợi: danh sách kho có `uploads.txt`, lệnh `cmp` không báo khác biệt và xuất hiện dòng `PASS`. Tệp nguồn có hai dòng, nhưng tệp phục hồi chỉ có dòng thứ nhất. Thay đổi thứ hai chưa nằm trong bản sao.

Các thao tác tạo, xem và phục hồi kho `tar` theo cùng nguyên lý được trình bày trong tài liệu Ubuntu; phục hồi thử vào đường dẫn khác tránh ghi đè dữ liệu đang dùng. [Ubuntu Server: How to back up using shell scripts](https://ubuntu.com/server/docs/how-to/backups/back-up-using-shell-scripts/)

**Giới hạn của phép thử:**

- Các thư mục vẫn ở cùng máy, thường cùng đĩa; đây không phải bản sao độc lập chống mất máy.
- Chưa có cơ sở dữ liệu, mã hóa, ACL, phụ thuộc ứng dụng hay kiểm tra nghiệp vụ.
- Số giây đo được chỉ là trích xuất và so sánh tệp mẫu, có thể bằng 0 do độ phân giải giây. Nó không phải RTO của dịch vụ.
- Không có cơ chế lịch chạy hay dọn bản cũ; cũng không chứng minh chính sách lưu giữ đã được thực thi.

## 9. Viết chính sách để có thể vận hành và kiểm chứng

Một bản chính sách ngắn nhưng dùng được cần có các trường sau:

| Trường | Nội dung cần ghi |
| --- | --- |
| Chủ sở hữu và phạm vi | Dịch vụ, nguồn dữ liệu, người chịu trách nhiệm và người phê duyệt phục hồi |
| Kịch bản được bảo vệ | Mất tệp, hỏng đĩa, mất máy, mất địa điểm, hỏng logic phát hiện muộn |
| Danh mục bao gồm/loại trừ | Vị trí thực, volume, dữ liệu ngoài máy và lý do loại trừ |
| Bộ phục hồi và tính nhất quán | Những thành phần phải đi cùng nhau và phương pháp ứng dụng hỗ trợ |
| RPO | Mục tiêu cho từng kịch bản; cách xác định điểm hợp lệ mới nhất |
| RTO | Mốc bắt đầu, điều kiện hoàn thành và các phụ thuộc |
| Lịch và thời gian hoàn tất | Khoảng cách giữa các điểm, độ trễ chấp nhận, xử lý khi lỗi |
| Vị trí và phân quyền | Kho nào độc lập với sự cố nào; ai được ghi, đọc và xóa |
| Lưu giữ | Các tầng lịch sử, múi giờ, phụ thuộc chuỗi và ngoại lệ giữ lại |
| Mã hóa và khóa | Nơi quản lý, người truy cập và cách lấy khi nguồn không còn |
| Giám sát | Cảnh báo tác vụ lỗi, điểm quá cũ, thiếu dung lượng hoặc không đọc được kho |
| Kiểm thử | Lịch phục hồi thử, mẫu được chọn và tiêu chí đạt |
| Rà soát | Khi đổi ứng dụng, thêm volume, tăng dữ liệu hoặc nâng cấp Ubuntu LTS |

Mẫu tiêu chí cho tình huống trên:

> Khi mất máy chủ nguồn, phục hồi cổng tài liệu với điểm dữ liệu tương thích cũ không quá 30 phút. Dịch vụ đạt các kiểm tra đăng nhập, mở tài liệu mẫu và tạo tài liệu thử trong 120 phút tính từ lúc gián đoạn. Giữ lịch sử theo các tầng đã duyệt; kiểm tra tuổi điểm phục hồi ngoài địa điểm và diễn tập trên máy riêng.

Lưu tài liệu phục hồi ở nơi người được ủy quyền có thể truy cập khi máy nguồn không còn. Không đặt bản hướng dẫn duy nhất trong chính máy cần phục hồi.

## 10. Kiểm chứng và duy trì

Có ba lớp bằng chứng khác nhau:

1. **Tác vụ đã chạy:** lịch được kích hoạt, tiến trình kết thúc và không báo lỗi.
2. **Bản sao đọc được:** kho truy cập được, đủ thành phần, kiểm tra toàn vẹn đạt.
3. **Dịch vụ phục hồi được:** dữ liệu đúng, chức năng thiết yếu dùng được và thời gian đạt mục tiêu.

Lớp trước không tự chứng minh lớp sau. Một hash đúng xác nhận tính toàn vẹn theo bản đối chiếu, không xác nhận dữ liệu ứng dụng nhất quán hoặc người dùng có thể làm việc.

Trong một lần diễn tập, ghi lại:

- Điểm phục hồi đã chọn, thời điểm dữ liệu và vị trí kho.
- Dữ liệu nào thực sự được đưa vào thử, không chỉ dữ liệu đã kê khai.
- Thời gian từng bước, thời gian chờ và người có quyền phê duyệt.
- Kết quả kiểm tra quyền, số lượng hoặc các quan hệ dữ liệu có ý nghĩa.
- RPO/RTO đạt hay không cho kịch bản được thử.
- Việc cần sửa: tăng băng thông, giảm phụ thuộc, bổ sung volume, điều chỉnh lưu giữ hoặc thay đổi quy trình.

Thử cả bản gần nhất lẫn một bản lịch sử cũ. Sau khi thêm ứng dụng Snap, chuyển volume, đổi nơi lưu dữ liệu hoặc nâng cấp Ubuntu LTS, rà lại phạm vi và thực hiện phép phục hồi phù hợp. Một chính sách đúng trước thay đổi có thể không còn bao phủ hệ thống sau thay đổi.

## 11. Tự kiểm tra

### Câu hỏi

1. RPO là 15 phút. Sự cố lúc 09:35, điểm dữ liệu hợp lệ mới nhất là 09:10. Bản đó hoàn tất truyền lúc 09:20. Mục tiêu có đạt không?
2. Có bản sao mới mỗi 5 phút nhưng chỉ giữ 24 giờ. Có bảo đảm khôi phục tệp bị xóa 7 ngày trước không?
3. Giải nén mất 12 phút, nhưng chờ máy thay thế 60 phút và kiểm tra ứng dụng 25 phút. Có thể báo RTO thực tế là 12 phút không?
4. Tại sao bỏ qua volume riêng dưới thư mục ứng dụng có thể không khiến tác vụ sao lưu báo lỗi?
5. Tại sao không nên xóa thủ công bản nền chỉ vì nó cũ hơn thời hạn giữ điểm phục hồi?

### Tự đối chiếu

1. Không. Điểm dữ liệu cũ 25 phút, vượt mục tiêu 15 phút. Không dùng thời điểm truyền xong để rút ngắn tuổi dữ liệu.
2. Không. Lịch chụp dày không thay thế lịch sử đủ dài.
3. Không. Theo quy ước đầu cuối của bài, ba bước đã là 97 phút, còn chưa kể các bước khác.
4. Công cụ có thể được cấu hình không đi qua filesystem khác; việc hoàn tất phạm vi đã cấu hình không có nghĩa phạm vi đó đầy đủ.
5. Các điểm còn được giữ có thể phụ thuộc vào bản nền; xóa nó có thể khiến cả chuỗi không phục hồi được.

## Kết luận

Thiết kế sao lưu bắt đầu bằng danh mục dữ liệu và khả năng dựng lại dịch vụ. RPO giới hạn mức cũ của dữ liệu phục hồi; RTO giới hạn thời gian để dùng lại; chính sách lưu giữ quyết định chiều sâu và độ chi tiết của lịch sử.

Một chính sách chỉ đáng tin khi đã kiểm tra dữ liệu đúng phạm vi, bản sao còn tồn tại trong kịch bản cần bảo vệ và phép phục hồi đạt mục tiêu đã thỏa thuận.
