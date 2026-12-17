# Quản lý vòng đời đối tượng, phân tầng lưu trữ và dữ liệu hết hạn

Một data lake thường tăng dung lượng ngay cả khi số giao dịch mỗi ngày không đổi. Ngoài dữ liệu hiện tại còn có phiên bản đối tượng cũ, snapshot bảng, tệp từ lần ghi lỗi, dữ liệu cách ly, checkpoint và các đầu ra đã được thay thế. Nếu chỉ đặt một quy tắc “xóa tệp cũ sau 30 ngày”, nền tảng có thể vừa bỏ sót bản sao cần xử lý, vừa xóa nhầm tệp mà một bảng đang sử dụng.

Quản lý vòng đời cần kết hợp mục đích giữ dữ liệu, mốc tính tuổi, yêu cầu truy xuất, quan hệ metadata và cơ chế xóa. Phân tầng lưu trữ là một phần tối ưu trong đó: chuyển dữ liệu sang một lớp có đặc tính phù hợp hơn, nhưng vẫn phải đáp ứng khả năng đọc, phục hồi và chi phí toàn chuỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt hết hạn nghiệp vụ, tuổi đối tượng, phiên bản không hiện hành và tệp không còn được tham chiếu.
- Viết chính sách vòng đời có phạm vi, mốc bắt đầu, thời hạn, ngoại lệ và bằng chứng hoàn tất rõ ràng.
- Chọn lớp lưu trữ theo yêu cầu đọc, thời gian khôi phục và cấu trúc phí, thay vì chỉ theo giá dung lượng.
- Phối hợp xóa dữ liệu với snapshot, metadata bảng, cache, sao lưu và backfill.
- Thiết kế dọn tệp tạm, dữ liệu cách ly, upload chưa hoàn tất và checkpoint một cách có kiểm soát.
- Đưa kiểm tra vòng đời vào điều phối, dbt, Spark và quy trình DataOps.

## 2. Vòng đời của dữ liệu không bằng tuổi của tệp

### 2.1. Một dữ kiện có nhiều bản biểu diễn

Một sự kiện nguồn có thể đi qua:

```text
Thông điệp nguồn
→ raw
→ bảng chuẩn hóa
→ bảng nghiệp vụ
→ bảng tổng hợp
→ dashboard/cache
→ tệp xuất
```

Ngoài chuỗi đó còn có snapshot, version cũ, sao lưu, tệp tạm và dữ liệu lỗi. Xóa một bản không tự làm mọi bản còn lại biến mất.

Cần biết chính sách áp dụng cho dữ kiện nào, vùng nào và mục đích nào. Raw dùng để tái xử lý, bảng nghiệp vụ phục vụ phân tích, log phục vụ điều tra; các mục đích có thể dẫn đến thời hạn khác nhau đã được chủ sở hữu xác định.

### 2.2. Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Điều không được tự suy ra |
|---|---|---|
| Dữ liệu hết hạn | Đã đến hạn xử lý theo chính sách áp dụng | Không tự có nghĩa object đã bị xóa |
| Object cũ | Ngày tạo/cập nhật object cách thời điểm đo một khoảng | Không chứng minh bản ghi bên trong hết hạn |
| Phiên bản không hiện hành | Một version object không còn là version hiện tại theo cơ chế dịch vụ | Không chứng minh không còn cần cho khôi phục hoặc mục đích khác |
| Tệp không thuộc snapshot hiện tại | Không nằm trong tập tệp hiện hành của bảng | Có thể vẫn được snapshot cũ hoặc reader hợp lệ tham chiếu |
| Tệp không được tham chiếu | Không thuộc các metadata/phạm vi cần giữ theo giao thức và kiểm tra phù hợp | Không nên kết luận chỉ từ một lần LIST prefix |
| Dữ liệu đã chuyển tầng | Nằm ở lớp lưu có đặc tính khác | Không tự thay đổi quyền, mục đích hoặc thời hạn được giữ |
| Dữ liệu không truy vấn được | Bị chặn khỏi đường phục vụ hiện tại | Không đồng nghĩa mọi byte hoặc bản sao đã bị xóa |

Những khác biệt này quyết định cách phát biểu trạng thái hoàn tất. “Không còn trong báo cáo” và “đã hết vòng đời ở mọi nơi trong phạm vi” là hai kết quả khác nhau.

## 3. Lập danh mục đối tượng và phụ thuộc

### 3.1. Không chỉ kiểm kê các bảng chính

| Nhóm | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Raw | Tệp nguồn, payload, nhật ký tiếp nhận | Cần đọc lại bao lâu, có trường nào không được giữ? |
| Chuẩn hóa | Bảng hiện tại, lịch sử phiên bản | Giữ lịch sử nào và những fact nào phụ thuộc? |
| Phục vụ | Fact, dimension, tổng hợp | Người dùng cần truy lại bao nhiêu kỳ/phiên bản? |
| Metadata bảng | Manifest, log giao dịch, snapshot | Những tệp nào còn được tham chiếu, cần giữ để phục hồi? |
| Dữ liệu tạm | Staging, spill, shuffle, kết quả chuẩn bị | Tác vụ nào còn dùng, khi nào được dọn? |
| Cách ly | Payload lỗi, bản ghi vi phạm | Ai xử lý, giữ bao lâu, có dữ liệu hạn chế không? |
| Checkpoint | Tiến độ và trạng thái của pipeline | Có thể khởi động lại từ đâu nếu xóa? |
| Lịch sử storage | Version cũ, marker hoặc bản sao theo dịch vụ | Xóa trạng thái hiện tại ảnh hưởng các version ra sao? |
| Sao lưu/cache/xuất | Backup, dashboard, tệp cho bên nhận | Phạm vi quản lý, thời hạn và quy trình khi khôi phục/chia sẻ là gì? |

Tên nhóm không tự xác định cơ chế. Ví dụ, một checkpoint có thể chứa trạng thái cần giữ chứ không chỉ là một tệp log có thể xóa tùy ý.

### 3.2. Metadata tối thiểu cho quản lý vòng đời

Có thể ghi ở catalog, bảng điều khiển hoặc hệ thống quản trị phù hợp:

```text
resource_id hoặc tên bảng/vùng
owner và mục đích
classification, phạm vi quyền
retention_policy_id và phiên bản
retention_anchor: mốc tính thời hạn
thời hạn, điều kiện hết hạn và ngoại lệ
storage_class hoặc chính sách phân tầng
phụ thuộc snapshot/manifest/checkpoint liên quan
phương thức xử lý hết hạn
bằng chứng lần chạy, kết quả và lỗi
```

Không cần chép mọi trường vào metadata từng object nếu có thể kế thừa đúng từ phạm vi quản lý. Tuy nhiên, phải biết một object hoặc bản ghi đang chịu chính sách nào, kể cả khi có ngoại lệ.

Không đưa email, token hoặc thông tin nhạy cảm vào tên khóa object để phục vụ phân loại. Đường dẫn có thể xuất hiện trong log hoặc công cụ kiểm kê có quyền rộng hơn nội dung dữ liệu.

## 4. Viết chính sách vòng đời có thể thực thi

Một phát biểu “giữ 30 ngày” cần được mở rộng:

```text
Phạm vi: tập dữ liệu hoặc nhóm đối tượng nào?
Mục đích giữ: phục vụ, tái xử lý, đối soát hay khôi phục?
Mốc tính: event_time, received_at, kết thúc giao dịch hay mốc khác?
Thời hạn: bao lâu, đơn vị và quy ước ranh giới nào?
Hành động: hạn chế truy cập, chuyển tầng, xóa bản ghi, xóa version hay xóa object?
Deadline: hành động phải hoàn tất vào lúc nào sau khi đủ điều kiện?
Ngoại lệ: trường hợp nào được giữ, ai xác nhận và khi nào xem lại?
Bản sao: raw, chuẩn hóa, published, snapshot, log, backup, cache và tệp xuất?
Khôi phục: làm sao không đưa dữ liệu hết hạn trở lại sử dụng?
Bằng chứng: đo, đối chiếu và lưu kết quả ra sao?
```

Các thời hạn phải được bên có trách nhiệm xác định theo mục đích, chính sách và yêu cầu áp dụng. Không lấy một con số quen thuộc rồi coi đó là quy định chung cho mọi nền tảng.

### 4.1. Định nghĩa ranh giới thời gian rõ

Một hợp đồng ví dụ có thể nói:

> Raw được giữ trong khoảng nửa mở `[received_at, received_at + 30 ngày)`, với một ngày bằng 24 giờ. Khi đạt mốc hết hạn, dữ liệu đủ điều kiện để tác vụ xử lý hết hạn thực hiện theo deadline riêng.

Theo quy ước đó, đúng mốc kết thúc đã là hết hạn. Tuy nhiên, “đủ điều kiện hết hạn” không phải “đã được xóa ngay trong mili giây đó”. Cần phân biệt thời điểm theo chính sách với thời điểm hành động thực sự hoàn tất.

Nếu dùng ngày lịch hoặc cuối tháng thay vì 24 giờ, phải ghi khác. Múi giờ và thời gian địa phương có thể làm quy tắc ngày khác một phép cộng số giờ, tùy vùng và lịch sử thời gian liên quan.

### 4.2. Đối tượng có thể chứa nhiều tuổi dữ liệu

Một tệp được tạo hôm nay có thể chứa sự kiện cũ từ tháng trước. Một tệp compact mới tạo có thể gộp bản ghi thuộc nhiều thời hạn. Tuổi object vì vậy không đủ để quyết định tuổi nghiệp vụ.

Nếu tất cả bản ghi trong một object có cùng nhóm hết hạn, chính sách theo object dễ thực hiện hơn. Nếu trộn nhiều nhóm, có thể cần xóa theo bản ghi qua giao thức bảng hoặc ghi lại tập còn được giữ, rồi dọn tệp không còn tham chiếu theo cơ chế phù hợp.

Không xóa toàn object chỉ vì bản ghi cũ nhất hết hạn; cũng không tự giữ mọi bản ghi đến khi bản mới nhất hết hạn nếu điều đó vượt yêu cầu.

### 4.3. Ngoại lệ phải có vòng đời riêng

Một ngoại lệ giữ dữ liệu cần có lý do, phạm vi, người chịu trách nhiệm, điều kiện kết thúc và cách xem lại. Khi ngoại lệ hết hiệu lực, dữ liệu phải quay lại đường xử lý chính sách thích hợp.

Không chỉ gắn nhãn `do_not_delete=true` rồi giữ mãi. Cũng không để tác vụ dọn tự bỏ qua mọi tài nguyên không có owner mà không báo; thiếu owner là một khoảng trống quản trị cần được xử lý.

## 5. Phân tầng lưu trữ theo khả năng truy xuất

Các dịch vụ có thể cung cấp những lớp lưu với tên thương mại khác nhau. Ở mức khái niệm:

| Nhóm đặc tính | Phù hợp với nhu cầu | Những yếu tố phải kiểm tra |
|---|---|---|
| Truy cập thường xuyên, đọc trực tiếp | Pipeline hằng ngày, báo cáo, dữ liệu đang thay đổi | Giá dung lượng, request, băng thông, mức phục vụ |
| Truy cập ít nhưng vẫn đọc trực tiếp | Dữ liệu lịch sử thỉnh thoảng truy vấn | Phí truy xuất, phí request, thời gian giữ tối thiểu nếu có |
| Lưu trữ cần phục hồi trước khi đọc | Dữ liệu hiếm dùng, yêu cầu chấp nhận chờ | Thời gian phục hồi, phí lấy dữ liệu, bản phục hồi tạm và giới hạn |

Không phải mọi lớp “lạnh” đều yêu cầu restore, và không phải mọi lớp có cùng bảo đảm sẵn sàng hay tính phí. Cần đọc đặc tính thực tế của dịch vụ/lớp định dùng trước khi triển khai.

### 5.1. Điều kiện phục hồi là điểm chặn trước khi tính giá

Nếu sản phẩm yêu cầu truy lại dữ liệu trong hai giờ nhưng phương án chỉ có bằng chứng phục hồi sau một ngày, phương án đó chưa đáp ứng yêu cầu, dù giá dung lượng thấp hơn nhiều.

Phải xét cả:

```text
thời gian yêu cầu phục hồi
+ chờ/cấp dữ liệu
+ đọc/chép sang môi trường xử lý
+ tái biến đổi
+ kiểm tra và công bố
```

Thời gian restore hoàn tất không tự bằng thời gian sản phẩm dữ liệu dùng lại được. Nếu nguồn phục hồi có hàng triệu tệp, thời gian đọc và xử lý sau restore cũng có thể đáng kể.

### 5.2. Tần suất đọc thay đổi theo loại sử dụng

Dữ liệu tháng trước có thể ít được dashboard đọc nhưng bị backfill nhiều lần khi sửa mô hình. Dữ liệu raw ít được người dùng trực tiếp truy vấn vẫn có thể được pipeline đọc thường xuyên.

Đo truy cập từ cả con người lẫn dịch vụ, theo byte, request và mục đích. “Không có truy vấn dashboard” chưa đủ để phân loại một tập dữ liệu là không còn hoạt động.

### 5.3. Không chuyển metadata cần thường xuyên sang lớp không phù hợp

Một bảng có dữ liệu cũ nhưng metadata, manifest hoặc checkpoint vẫn cần đọc để lập kế hoạch và phục hồi. Chuyển chúng sang lớp phải chờ restore có thể làm tác vụ không khởi động được đúng hạn.

Cần khảo sát loại object và yêu cầu truy cập, thay vì chuyển toàn prefix theo cùng một tuổi. Các khả năng chuyển lớp cho metadata bảng cũng phải tương thích với giao thức và công cụ đang dùng.

## 6. Tính chi phí toàn vòng đời

### 6.1. Mô hình khái niệm

```text
Chi phí phương án trong kỳ
    = dung lượng theo từng lớp
    + thao tác chuyển lớp nếu áp dụng
    + request đọc/ghi/liệt kê và metadata nếu tính phí
    + phí truy xuất hoặc restore nếu áp dụng
    + truyền dữ liệu nếu áp dụng
    + compute đọc lại/biến đổi/dọn dữ liệu
    + phần lưu tối thiểu hoặc xóa sớm nếu áp dụng
    + các dịch vụ nền liên quan
```

Một phần có thể nằm trong đơn giá gộp. Xác nhận cách tính để tránh cộng hai lần. Nêu rõ đơn vị GB/TB hoặc GiB/TiB, thời gian tính phí và phạm vi có/không được đưa vào ước lượng.

Giữ nhiều version có thể làm byte tính phí lớn hơn dung lượng dữ liệu hiện hành mà người dùng nhìn thấy. Compaction, rewrite và chạy song song cũng có thể tạo giai đoạn giữ nhiều bản.

### 6.2. Ví dụ: giá dung lượng thấp hơn chưa chắc tổng thấp hơn

Đây là số liệu học tập giả định, không phải bảng giá của nhà cung cấp. Trong một tháng, một tập dữ liệu có dung lượng tính phí trung bình **10 TB-tháng**. Giả sử cùng quy ước TB và không có bậc giá, làm tròn hoặc khoản tối thiểu trong ví dụ này.

Hai phương án:

```text
Lớp H: 20 đơn vị tiền/TB-tháng, không có phí truy xuất riêng trong bài
Lớp C: 8 đơn vị tiền/TB-tháng, truy xuất 10 đơn vị tiền/TB đọc
```

Chỉ xét dung lượng và truy xuất:

| Lượng đọc trong tháng | H | C |
|---|---:|---:|
| 1 TB | 10 × 20 = 200 | 10 × 8 + 1 × 10 = 90 |
| 20 TB | 200 | 10 × 8 + 20 × 10 = 280 |

Dữ liệu trung bình 10 TB có thể được đọc 20 TB vì có nhiều lần quét. Lượng đọc không bị giới hạn bằng dung lượng đang lưu.

Trong mô hình này, hai phương án bằng nhau khi `80 + 10 × lượng_đọc_TB = 200`, tức **12 TB đọc/tháng**. Đây chỉ là điểm cân bằng của hai khoản đã nêu. Request, truyền dữ liệu, compute, restore và yêu cầu phục vụ có thể làm kết quả thực tế khác.

### 6.3. Thời gian giữ tối thiểu có thể làm chuyển tầng sát hạn không có lợi

Một ví dụ độc lập: dữ liệu hết hạn vào ngày tuổi 90, nhưng được chuyển vào một lớp tại tuổi 80. Giả sử lớp mới có quy tắc tính phí tương đương tối thiểu 30 ngày cho dung lượng đã chuyển và cách tính này đã được xác nhận trong bài.

Dữ liệu chỉ ở lớp đó 10 ngày trước hết hạn, nhưng phần dung lượng vẫn bị tính tương đương 30 ngày; còn 20 ngày phí tối thiểu ngoài thời gian giữ thực tế. Không nên giữ dữ liệu thêm chỉ để “dùng hết” khoản phí nếu thời hạn không cho phép.

Khi thiết kế thật, xác minh quy tắc của dịch vụ: thời điểm bắt đầu, thao tác nào kích hoạt, đơn vị tối thiểu và cách tính khi chuyển/xóa. Không suy một công thức chung cho mọi lớp.

### 6.4. Nhiều object nhỏ tạo thêm đánh đổi

Một số mô hình có phí request, kích thước tính phí tối thiểu hoặc metadata theo object. Hàng triệu object nhỏ có thể khác nhiều với cùng dung lượng được tổ chức thành ít tệp phù hợp hơn.

Gộp tệp có thể giúp, nhưng cần compute, đọc/ghi và lịch sử chuyển tiếp. Với bảng lakehouse, compaction phải đi qua cơ chế bảng tương thích. Không gộp tệp ngoài giao thức rồi xóa bản cũ chỉ vì byte tổng trông không đổi.

## 7. Tình huống: tuổi tiếp nhận khác tuổi sự kiện

Đây là tình huống học tập giả định. Mọi timestamp dùng **UTC** để phép cộng 30 ngày × 24 giờ rõ ràng; trong một hệ thống thật có thể dùng quy tắc khác đã được xác định.

Chính sách raw trong bài:

- Giữ theo `received_at`, không theo `event_time`.
- Khoảng giữ là `[received_at, received_at + 30 ngày)`.
- Một object raw trong bộ chuẩn chỉ chứa một nhóm thời điểm tiếp nhận, nên có thể áp dụng hết hạn nguyên object.
- Không có ngoại lệ giữ hoặc khóa lưu trữ trong bộ chuẩn.
- Đánh giá lúc **2026-06-01 00:00:00 UTC**.

### 7.1. Các object

| Object | event_time | received_at | Mốc hết hạn theo chính sách |
|---|---|---|---|
| A | 2026-05-01 00:00 | 2026-05-01 00:00 | 2026-05-31 00:00 |
| B | 2026-04-01 00:00 | 2026-05-25 00:00 | 2026-06-24 00:00 |
| C | 2026-05-02 00:00 | 2026-05-02 00:00 | 2026-06-01 00:00 |

Tại thời điểm đánh giá, A và C đã đủ điều kiện hết hạn. C đúng mốc kết thúc nên đã nằm ngoài khoảng giữ. B còn phải giữ theo chính sách raw, dù sự kiện bên trong xảy ra trước A.

Không lấy quy tắc này làm thời hạn chung cho bảng nghiệp vụ. Bảng chuẩn hóa có thể có chính sách theo thời gian nghiệp vụ khác, được xác định riêng.

### 7.2. Vì sao không dùng ngày tạo object thay cho received_at?

Giả sử A được sao chép lại ngày 30/05 để thay đổi cách tổ chức. Nếu chính sách vẫn theo lần tiếp nhận ban đầu, việc tạo object mới không tự kéo dài hạn đến cuối tháng 06.

Cần giữ mốc chính sách trong metadata hoặc bảng điều khiển đáng tin cậy. Nếu thao tác sao chép làm thay đổi ngày tạo/cập nhật do storage cung cấp, lifecycle rule chỉ dựa vào tuổi object có thể không còn thực thi đúng ý nghĩa mong muốn.

Ngược lại, nếu một dữ liệu mới được tiếp nhận nhưng có `event_time` rất cũ như B, dùng ngày sự kiện sẽ xóa sớm hơn chính sách raw đã nêu và có thể làm mất khả năng kiểm tra lần tiếp nhận vừa xảy ra.

### 7.3. Sau compaction có dữ liệu trộn tuổi

Giả sử một bảng chuẩn hóa gộp dữ kiện từ A và B vào tệp X mới tạo. Chính sách của bảng đã được xác định là theo mốc tiếp nhận từng bản ghi trong phạm vi bài mở rộng này.

Không thể xóa X nguyên tệp chỉ vì A hết hạn, vì B vẫn còn trong khoảng giữ. Cũng không được tự giữ A đến hạn của B nếu phải thực thi hạn của từng bản ghi.

Cần dùng thao tác bảng/ghi lại dữ liệu phù hợp để loại phần A khỏi trạng thái được phục vụ, rồi dọn tệp vật lý cũ khi không còn tham chiếu theo giao thức và deadline liên quan. Nếu thời hạn vật lý không thể đáp ứng do snapshot đang giữ, đó là mâu thuẫn thiết kế cần giải quyết, không phải lý do tuyên bố đã xóa hết.
## 8. Bảng lakehouse và chính sách đối tượng phải phối hợp

### 8.1. Tuổi tệp không chứng minh tệp không còn cần

Một tệp được tạo lâu trước vẫn có thể thuộc snapshot hiện tại vì dữ liệu không thay đổi. Tệp mới hôm qua có thể đã bị thay thế trong một commit mới nhưng còn cần cho snapshot cũ.

Đặt lifecycle xóa mọi tệp dữ liệu theo tuổi object có thể làm metadata bảng vẫn trỏ đến tệp đã bị xóa. Bảng có thể chỉ lỗi khi truy vấn đúng phạm vi đó hoặc khi đọc một phiên bản cũ.

Cơ chế bảo trì/xóa tệp phải hiểu giao thức bảng. Các rule storage chỉ được áp dụng khi đã được thiết kế tương thích với metadata và vòng đời bảng, theo khả năng được kiểm chứng của nền tảng.

### 8.2. Xóa bản ghi hiện tại không tự xóa lịch sử vật lý

Một thao tác xóa có thể làm bản ghi không còn xuất hiện trong snapshot hiện hành. Tùy định dạng/giao thức và engine, các byte cũ có thể còn trong tệp, lịch sử, snapshot hoặc cơ chế xóa của bảng.

Cần xác định yêu cầu đang nói đến:

- Không còn trong kết quả truy vấn được phục vụ.
- Không thể truy qua các phiên bản/lối truy cập thuộc phạm vi.
- Không còn trong các bản dữ liệu vật lý có thể đọc theo phạm vi cần xử lý.
- Hoàn tất vòng đời của sao lưu hoặc bản sao theo chính sách.

Cơ chế thực hiện và bằng chứng khác nhau. Không dùng một lần `DELETE` thành công để khẳng định cả bốn điều đã đạt.

### 8.3. Snapshot và reader đang hoạt động

Một snapshot cũ có thể được giữ để tái lập hoặc phục hồi. Reader lâu chạy có thể vẫn cần tập tệp của snapshot đã chọn.

Thời gian giữ snapshot, thời hạn dọn tệp và thời lượng reader cần được thiết kế cùng nhau. Dọn quá sớm có thể phá truy vấn; giữ quá lâu có thể không đáp ứng vòng đời hoặc làm chi phí tăng.

Ví dụ một hợp đồng yêu cầu xử lý hết hạn vật lý trong 24 giờ, nhưng thiết kế giữ lịch sử có thể đọc 48 giờ. Nếu dữ liệu hết hạn vẫn nằm trong lịch sử đó, hai điều kiện mâu thuẫn trong phạm vi đã nêu. Phải đổi tổ chức dữ liệu, cách bảo vệ/lịch sử hoặc yêu cầu thông qua chủ sở hữu thích hợp; không đánh dấu đạt bằng cách chỉ kiểm tra snapshot hiện tại.

### 8.4. Metadata cần giữ lâu hơn hoặc ngắn hơn dữ liệu tùy mục đích

Một số metadata cần giữ để giải thích những phiên bản còn được phép tồn tại. Metadata khác có thể chứa định danh, đường dẫn hoặc giá trị nhạy cảm cần giới hạn vòng đời riêng.

Không coi mọi metadata là vô hại hoặc giữ mãi. Đồng thời, không xóa log giao dịch/manifest cần thiết rồi giữ lại các tệp không thể hiểu đúng nữa.

## 9. Versioning, xóa hiện hành và các bản sao storage

Một dịch vụ có thể giữ nhiều version của cùng key. Một thao tác xóa trạng thái hiện tại có thể tạo marker hoặc thay đổi cách nhìn hiện hành mà chưa xóa mọi version, tùy cơ chế đang dùng.

Khảo sát riêng:

- Version hiện hành và không hiện hành được nhận diện thế nào?
- Rule cho mỗi nhóm có khác nhau không?
- Đọc bằng version ID có còn được phép không?
- Object lock/retention/hold nào có thể chặn xóa trong phạm vi?
- Replica hoặc sao lưu có chính sách và độ trễ riêng không?
- Những thao tác nào cần quyền bổ sung để xử lý lịch sử?

Không giả định bật versioning đồng nghĩa đã có một kế hoạch backup hoàn chỉnh. Cũng không tắt/xóa lịch sử tùy ý để giải quyết dung lượng mà chưa xem mục tiêu khôi phục và vòng đời.

### 9.1. Chuyển lớp một version không tự chuyển mọi version

Hành vi phụ thuộc dịch vụ và rule. Cần kiểm tra đối tượng rule áp dụng là hiện hành, không hiện hành hay một phạm vi khác. Một kho có nhiều version cũ có thể tiếp tục tốn dung lượng dù dữ liệu hiện hành đã được tối ưu.

### 9.2. Quyền cấm xóa là một điều kiện vận hành

Tác vụ dọn có thể chọn đúng tài nguyên nhưng không đủ quyền hoặc bị cơ chế giữ chặn. Phải ghi trạng thái thất bại, nguyên nhân và trách nhiệm xử lý.

Không báo hoàn tất chỉ vì đã phát lệnh xóa cho mọi khóa. Đối chiếu kết quả và phạm vi còn lại theo khả năng dịch vụ, đồng thời biết việc liệt kê/đọc đang phản ánh trạng thái nào.

## 10. Dọn dữ liệu tạm, cách ly và checkpoint

### 10.1. Tệp tạm cần trạng thái lần chạy

Một thư mục cũ có thể thuộc lần chạy lỗi, nhưng cũng có thể là đầu vào phục hồi còn được giữ. Quy tắc dọn nên xét run status, thời gian, quyền sở hữu và khả năng có writer/reader hoạt động.

Không dọn chỉ theo tên `tmp` hoặc một khoảng tuổi tùy ý nếu chưa biết ranh giới sử dụng. Khi nhiều lần chạy chồng, mỗi lần cần namespace hoặc metadata rõ để không xóa dữ liệu của nhau.

### 10.2. Upload chưa hoàn tất có thể cần đường xử lý riêng

Một số cơ chế upload nhiều phần giữ các phần đã gửi ngay cả khi đối tượng cuối chưa hoàn tất. Cần cơ chế kiểm kê/dọn phù hợp dịch vụ, cùng giới hạn thời gian không phá upload hợp lệ còn hoạt động.

Số object nhìn thấy trong một LIST thông thường chưa chắc phản ánh mọi phần dung lượng/tài nguyên đang được giữ. Theo dõi chỉ số và API tương ứng nếu cơ chế upload đó được dùng.

### 10.3. Cách ly không phải nơi lưu vô thời hạn

Bản ghi lỗi cần có owner, lý do, mốc thời gian và quyết định: sửa, nạp lại, chấp nhận ngoại lệ hoặc xử lý hết hạn. Payload có thể nhạy cảm như nguồn, nên không mở quyền rộng vì mục tiêu điều tra.

Nếu xóa dữ liệu cách ly khi chưa giải quyết, phải biết ảnh hưởng tới khả năng tái xử lý và độ đầy đủ đầu ra. Một tổng chất lượng “không còn lỗi đang lưu” có thể chỉ do đã xóa bằng chứng, không phải đã sửa dữ liệu.

### 10.4. Checkpoint phải gắn với quy trình khôi phục

Xóa checkpoint có thể khiến tác vụ đọc lại, mất trạng thái hoặc không biết tiếp tục từ đâu, tùy công cụ. Không đặt nó vào cùng rule dọn log chung nếu vẫn cần phục hồi.

Ngược lại, checkpoint của pipeline đã ngừng có thể không cần giữ mãi. Cần quyết định kết thúc, dữ liệu nguồn cần để dựng lại và bằng chứng vận hành phù hợp.

Trong xử lý liên tục, trạng thái công cụ có thể chứa dữ liệu về thực thể. Vòng đời của nó cũng phải được khảo sát, không chỉ vòng đời bảng đầu ra.

## 11. Xóa và ngăn dữ liệu quay lại khi phục hồi

### 11.1. Lineage xác định phạm vi ảnh hưởng

Một quyết định hết hạn hoặc xóa có thể tác động đến raw, bảng chuẩn hóa, bảng nghiệp vụ, tệp xuất, cache và dữ liệu huấn luyện. Không phải mọi tổng hợp cần xử lý giống nhau; điều đó phụ thuộc nội dung còn giữ và chính sách đã xác định.

Cần ghi các điểm thuộc quyền quản lý và những bên nhận phải phối hợp. Không tuyên bố đã xử lý toàn bộ bên ngoài chỉ vì đã gửi một lệnh hoặc thông báo mà chưa có bằng chứng theo hợp đồng.

### 11.2. Backfill phải tôn trọng trạng thái vòng đời

Một pipeline có thể loại dữ liệu đúng hôm nay rồi tái tạo nó ngày mai từ raw hoặc snapshot cũ. Đường backfill cần áp dụng các quyết định xóa/giới hạn còn hiệu lực.

Có thể cần metadata tối thiểu để ngăn tái nhập. Metadata đó cũng có mục đích, quyền và thời hạn riêng; không giữ một danh sách định danh rộng hơn mức cần thiết mà không xem chính sách.

### 11.3. Sao lưu và khôi phục cần quy trình rõ

Sao lưu có thể không được chỉnh từng bản ghi cùng cách với bảng hoạt động. Tuy nhiên, phải biết thời hạn giữ, quyền khôi phục và các bước sau restore để dữ liệu không quay lại trạng thái sử dụng ngoài phạm vi được phép.

Một quy trình phục hồi có thể cần khôi phục vào vùng hạn chế, áp dụng các quyết định vòng đời còn hiệu lực, kiểm tra rồi mới công bố. Chi tiết phụ thuộc yêu cầu và khả năng thực tế; không mặc định restore xong là cho người dùng đọc ngay.

## 12. Tổ chức tác vụ vòng đời có thể kiểm chứng

Một luồng khái niệm:

```mermaid
flowchart TD
    I[Kiểm kê tài nguyên và metadata] --> P[Áp dụng phiên bản chính sách]
    P --> E[Xác định ứng viên xử lý]
    E --> C[Kiểm tra tham chiếu, ngoại lệ và trạng thái hoạt động]
    C --> A[Thực hiện chuyển tầng hoặc xử lý hết hạn]
    A --> V[Đối chiếu kết quả và tài nguyên còn lại]
    V --> R[Lưu bằng chứng, cảnh báo và cập nhật trạng thái]
    C --> B[Giữ lại có lý do hoặc báo mâu thuẫn]
```

### 12.1. Lập danh sách ứng viên trước thao tác

Danh sách nên ghi tài nguyên, policy version, mốc tính, hành động, lý do, trạng thái tham chiếu và ngoại lệ. Với thao tác có tác động lớn, một bước xem trước có thể phát hiện rule chọn quá rộng trước khi thực thi theo quy trình đã được tổ chức xác định.

Danh sách không nên trở thành một kế hoạch cũ được dùng mãi. Giữa lúc chọn và lúc thực hiện, writer/metadata có thể thay đổi. Cần cơ chế phối hợp, điều kiện hoặc tái kiểm tra đủ để không xử lý tài nguyên vừa trở lại trạng thái đang dùng.

### 12.2. Ghi kết quả từng phạm vi

Phân biệt ít nhất:

```text
Chưa đến hạn
Đủ điều kiện, chờ thực hiện
Đã chuyển lớp theo xác nhận
Đã loại khỏi trạng thái phục vụ
Đã hoàn tất mức xóa cần chứng minh trong phạm vi
Bị giữ bởi ngoại lệ/chính sách khác
Lỗi quyền, lỗi kỹ thuật hoặc còn tham chiếu
```

Không gộp mọi trạng thái thành `SUCCESS/FAIL` nếu người vận hành cần biết những bước còn lại. Bằng chứng không cần chứa payload nhạy cảm; định danh được phép và mã trạng thái thường đủ để đối chiếu.

### 12.3. Retry và tính lặp an toàn

Thực thi lại cùng danh sách không được xóa nhầm phiên bản mới hoặc tạo tác động ngoài chính sách. Tham chiếu cần đủ cụ thể như version/snapshot hoặc điều kiện tương ứng khi nền tảng hỗ trợ.

Một lệnh xóa theo key hiện tại có thể không tương đương xóa version đã được chọn trước đó nếu writer đã ghi mới. Phải chọn cơ chế và ranh giới phù hợp, thay vì coi mọi DELETE là cùng một hành động.

## 13. Phối hợp Spark, dbt, điều phối và DataOps

### 13.1. Spark và bảng lakehouse

Dùng thao tác xóa, rewrite, hết hạn snapshot hoặc dọn tệp mà engine/giao thức hỗ trợ cho bảng đang dùng. Kiểm chứng khả năng và giới hạn thật sự; tên thao tác không bảo đảm mọi version hoặc byte cũ đã hết vòng đời.

Theo dõi số bản ghi bị ảnh hưởng, tệp đọc/ghi, snapshot và thời gian hoàn tất. Sau rewrite/compaction, tuổi object mới không được làm mất mốc retention của bản ghi nếu chính sách dựa trên mốc đó.

### 13.2. dbt và các biểu diễn dẫn xuất

Một mô hình dbt lọc bỏ bản ghi cũ trong view có thể làm chúng không xuất hiện qua view đó, nhưng bảng nguồn và bảng vật chất hóa khác vẫn có thể giữ dữ liệu. Cần phân biệt lọc phục vụ với thực thi hết hạn ở nơi lưu.

Với incremental, việc một bản ghi không còn được chọn không tự xóa nó khỏi đích. Cần chiến lược cập nhật/xóa theo engine và mô hình thực tế, cùng ca kiểm tra dữ liệu quá hạn.

Các bản tổng hợp, snapshot mô hình và dữ liệu kiểm tra lỗi cũng cần owner và chính sách. Không để kết quả kiểm tra tạo một bản sao giữ lâu hơn đầu vào mà không có lý do.

### 13.3. Điều phối và công bố

Tác vụ vòng đời cần phối hợp với writer, backfill và reader phù hợp. Nếu dọn trước khi một backfill hợp lệ đọc dữ liệu, mục tiêu phục hồi có thể không đạt; nếu luôn trì hoãn vì có pipeline, thời hạn xử lý có thể bị vi phạm.

Đặt cửa sổ, deadline và cơ chế phối hợp theo nhu cầu đã thống nhất. Không giải quyết mâu thuẫn chỉ bằng thêm retry hoặc kéo dài retention âm thầm.

### 13.4. DataOps quản lý chính sách như một thay đổi có ảnh hưởng

Lưu phiên bản rule, code, cấu hình và bằng chứng thử. Một thay đổi từ 90 xuống 30 ngày có thể ảnh hưởng nhiều dữ liệu ngay lần đầu chạy; cần tính phạm vi, khôi phục còn cần và điều kiện triển khai.

Theo dõi các chỉ số:

- Byte/object/bản ghi theo vùng, lớp và policy.
- Dữ liệu đủ điều kiện nhưng chưa xử lý, cùng tuổi quá hạn.
- Ngoại lệ còn hiệu lực và đã quá hạn xem lại.
- Version/snapshot/tệp thừa và dữ liệu tạm.
- Request, phí truy xuất, restore, compute và dung lượng tính phí.
- Thời gian phục hồi thực tế từ từng lớp.
- Số lần backfill/restore tạo lại dữ liệu đáng ra không được sử dụng.

Một biểu đồ dung lượng giảm chưa chứng minh đã xử lý đúng phạm vi; cũng có thể đã xóa nhầm. Cần số đo chất lượng và tham chiếu bên cạnh chi phí.

## 14. Bộ tình huống nghiệm thu

| Ca độc lập | Điều cần chứng minh |
|---|---|
| Sự kiện cũ nhưng vừa nhận | Mốc retention được áp đúng, không nhầm với event_time |
| Đúng thời điểm hết hạn | Quy tắc nửa mở/ranh giới ngày được thực hiện nhất quán |
| Sao chép hoặc compact | Không tự kéo dài tuổi chính sách của dữ kiện |
| Tệp vẫn thuộc snapshot hiện tại | Rule object không xóa nhầm tệp bảng đang dùng |
| Dữ liệu loại khỏi hiện hành nhưng còn lịch sử | Trạng thái hoàn tất phản ánh đúng mức yêu cầu |
| Reader đang đọc snapshot cũ | Dọn tuân thủ thời hạn và cơ chế quản lý reader đã chọn |
| Version object cũ | Không bỏ sót chỉ vì key hiện tại đã biến mất |
| Quyền hoặc hold chặn xóa | Báo còn tồn tại và giao trách nhiệm, không ghi thành công giả |
| Restore/backfill | Không tái công bố dữ liệu đã hết hạn theo quyết định còn hiệu lực |
| Chuyển sang lớp cần chờ | Phục hồi cả chuỗi đạt yêu cầu, không chỉ restore object |
| Xóa gần thời hạn lưu tối thiểu | Chi phí được tính đúng và không giữ dữ liệu trái chính sách để tiết kiệm |

Dùng dữ liệu tổng hợp và tài nguyên thử có phạm vi xác định. Không diễn tập xóa diện rộng trên dữ liệu đang phục vụ nếu chưa có kế hoạch và quyền tương ứng.

Các thử nghiệm hữu hạn kiểm chứng tích hợp trong cấu hình đã thử. Chúng không thay thế việc đọc đúng bảo đảm của dịch vụ, engine, loại bảng và phiên bản triển khai.

## 15. Bài tập tự kiểm tra

### Bài 1: Chọn đúng mốc hết hạn

Dùng chính sách raw và A/B/C của bài, đánh giá tại 01/06/2026 00:00 UTC.

Object nào đủ điều kiện hết hạn? Vì sao B có event_time cũ nhất nhưng còn phải giữ? Nếu A được sao chép sang key mới ngày 30/05, mốc chính sách của dữ kiện có tự đổi không?

### Bài 2: Chuyển tầng có thật sự rẻ hơn?

Dùng dữ kiện 10 TB-tháng của ví dụ, H giá 20/TB-tháng, C giá 8/TB-tháng và 10/TB đọc. Nếu tháng đọc 20 TB, hai chi phí đã nêu là bao nhiêu?

Nếu lớp C cần phục hồi lâu hơn hạn sản phẩm cho phép, có được chọn chỉ vì một tháng khác ít đọc hơn và rẻ hơn không?

### Bài 3: Xóa theo tuổi tệp bảng

Một bảng có snapshot hiện hành tham chiếu tệp tạo cách đây 60 ngày. Rule storage định xóa mọi tệp hơn 30 ngày. Pipeline vừa compact một số tệp khác hôm qua.

Vì sao tuổi tệp không đủ để quyết định? Cần xem metadata nào và công cụ nào có thẩm quyền thực hiện bảo trì bảng? Compaction có tự làm mọi dữ kiện trở thành dữ liệu mới theo chính sách không?

### Bài 4: Xóa logic và lịch sử

Bản ghi đã không xuất hiện qua view published, nhưng còn trong bảng chuẩn hóa, snapshot cũ và tệp xuất có thời hạn riêng.

Có thể nói đã xóa hết trong nền tảng chưa? Cần ghi những trạng thái, phạm vi và bằng chứng nào trước khi dùng từ hoàn tất?

### Bài 5: Backfill đưa dữ liệu trở lại

Một quyết định xóa đã được thực hiện ở bảng phục vụ. Backfill sau đó đọc raw cũ và ghi lại dữ liệu đó.

Thiết kế thiếu những phụ thuộc hoặc chính sách nào? Hãy đề xuất ca nghiệm thu bao gồm cả xóa, khôi phục và công bố, cùng giới hạn dữ liệu lưu để thực thi quyết định.

### Bài 6: Minimum duration

Dữ liệu chuyển sang lớp C tại tuổi 80 ngày, hết hạn tuổi 90 ngày. Trong ca giả định, C tính phí tương đương tối thiểu 30 ngày từ lúc chuyển.

Thực tế giữ ở C bao lâu, bị tính tương đương bao lâu và phần chênh là bao nhiêu? Có nên kéo dài thời hạn dữ liệu thêm 20 ngày chỉ để tránh cảm giác trả phí không dùng không?

## 16. Gợi ý tự đối chiếu

**Bài 1:** A hết hạn từ 31/05; C đúng mốc hết hạn 01/06 nên cả hai đủ điều kiện. B được nhận 25/05 và hết hạn 24/06, vì raw giữ theo received_at. Sao chép A không tự thay mốc đã được chính sách gắn với dữ kiện; cần metadata đủ để không khởi động lại thời hạn ngoài ý muốn.

**Bài 2:** H là 200, C là 280 đơn vị tiền cho hai khoản dung lượng/truy xuất. Chưa gồm các khoản khác. Nếu yêu cầu phục hồi không đạt thì phương án chưa đủ điều kiện, dù một mức đọc khác có thể rẻ hơn. Cần đổi thiết kế hoặc yêu cầu qua người sở hữu phù hợp, không tự đánh đổi khả năng phục hồi lấy giá.

**Bài 3:** Tệp cũ có thể đang được dùng, tệp mới có thể chứa dữ kiện cũ. Cần metadata/snapshot/log giao dịch cùng các reader và chính sách lịch sử. Dùng cơ chế engine/giao thức hỗ trợ cho bảng đó, kiểm chứng tương thích với rule storage. Compaction thay biểu diễn vật lý, không tự đổi tuổi nghiệp vụ hoặc received_at của bản ghi.

**Bài 4:** Chưa đủ cơ sở. Đã có bằng chứng một đường phục vụ không trả bản ghi; những nơi khác còn giữ theo trạng thái đã nêu. Cần xác định yêu cầu áp dụng cho từng bản, xử lý hoặc ngoại lệ có thời hạn, xác nhận kết quả và phạm vi còn lại. Đừng gộp “không thấy trong view” thành “mọi byte đã bị loại”.

**Bài 5:** Thiếu đường thực thi vòng đời xuyên raw/đầu ra hoặc thiếu việc áp dụng quyết định còn hiệu lực khi xử lý lại. Ca thử nên xóa trong phạm vi kiểm thử, chạy backfill/restore vào vùng hạn chế, kiểm tra dữ liệu bị loại không quay lại đường công bố, rồi xác minh đầu ra còn lại. Metadata ngăn tái nhập cần tối thiểu, có quyền và thời hạn riêng theo mục đích.

**Bài 6:** Giữ thực tế 10 ngày, tính phí tương đương 30, chênh 20 ngày theo giả định. Không kéo dài dữ liệu nếu chính sách không cho phép. Tính chi phí trước khi chuyển để chọn thời điểm/lớp phù hợp; chi phí đã phát sinh không tạo quyền giữ dữ liệu thêm.

## 17. Ghi nhớ

Vòng đời dữ liệu phải xác định mục đích, mốc tính, thời hạn, bản sao, ngoại lệ và mức hoàn tất cần chứng minh. Tuổi object, trạng thái hiện hành và việc không còn trong truy vấn không tự nói lên toàn bộ vòng đời.

Phân tầng lưu trữ cần đáp ứng đường đọc/phục hồi và chi phí toàn chuỗi. Phối hợp rule object với metadata bảng, snapshot, checkpoint, backfill và công bố; quản lý thay đổi cùng Spark, dbt, điều phối và DataOps để giảm chi phí mà vẫn giữ tính đúng và khả năng giải thích.