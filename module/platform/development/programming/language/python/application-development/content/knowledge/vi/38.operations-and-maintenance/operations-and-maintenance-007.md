# Quản lý dung lượng, dữ liệu tạm và vòng đời dữ liệu

> **Trọng tâm bài học:** Lập ngân sách dung lượng có giới hạn cho ứng dụng Python và đối chiếu vòng đời từng loại dữ liệu bằng hồ sơ tĩnh. **Nguyên tắc cốt lõi:** Phần dự phòng, quyền phê duyệt và yêu cầu bảo toàn phải được xét riêng; dữ liệu đến hạn đánh giá không đồng nghĩa được phép thay đổi hoặc đã tạo thêm dung lượng trống.

## Mục tiêu học tập

- Phân biệt giới hạn dung lượng, luân chuyển, thời hạn lưu giữ và bảo toàn hồ sơ.
- Tính nhu cầu dung lượng gồm tăng trưởng, công việc đồng thời, công việc theo kế hoạch và dự phòng từ bảng số liệu cho trước.
- Kiểm chứng phân loại, mốc sự kiện, nguồn tái tạo và phụ thuộc trước khi lập đề xuất vòng đời dữ liệu.
- Lập phiếu rà soát thể hiện đủ kết luận, lý do, ngoại lệ và bên chịu trách nhiệm mà không thay đổi hồ sơ nguồn.
- Phát hiện việc đếm trùng ngân sách hoặc ghi nhận dung lượng thu hồi khi chưa có bằng chứng.

Ứng dụng Python không chỉ tạo ra mã và kết quả trả về. Một công cụ dòng lệnh có thể tạo bản xuất trung gian; API có thể tiếp nhận tệp; tác vụ nền có thể tạo nhiều phiên bản báo cáo; ứng dụng web triển khai qua WSGI hoặc ASGI còn có dữ liệu của nhiều yêu cầu cùng tồn tại. Dung lượng phải đủ cho cả dữ liệu cần giữ và phần phát sinh đồng thời, chứ không chỉ đủ cho kích thước cơ sở dữ liệu hôm nay.

Quản lý vòng đời dữ liệu trả lời một câu hỏi khác: dữ liệu nào được giữ, trong bao lâu, theo phê duyệt nào, và khi nào phải bảo toàn dù đã quá hạn thông thường? Thiếu dung lượng không biến một hồ sơ cần lưu thành dữ liệu được phép loại bỏ.

Bài học này chỉ sử dụng các bảng và hồ sơ tổng hợp tĩnh do nhóm học tập sở hữu, không chứa dữ liệu cá nhân hoặc dữ liệu của bên khác. Mọi tên nhóm, mã hồ sơ, mức dung lượng và thời hạn đều là giả định. Không có địa chỉ máy chủ, đường dẫn lưu trữ, thông tin xác thực, lệnh vận hành hay ví dụ thực thi. Các quyết định trong bài là kết quả đánh giá trên giấy; không tạo tải, không làm đầy tài nguyên và không thay đổi hoặc xóa dữ liệu.

## 1. Phân loại trước khi lập kế hoạch

### 1.1. “Tạm” là một cam kết về vòng đời, không phải tên gọi

Không thể kết luận một đối tượng có thể bỏ chỉ vì tên có chữ “temp”, đã lâu không truy cập hoặc nằm trong nhóm lưu trữ trung gian. Một bản xuất trung gian có thể là bản duy nhất giải thích được kết quả đã gửi cho người dùng. Một bộ nhớ đệm có thể đã vô tình trở thành nơi lưu duy nhất của một trạng thái quan trọng.

Mỗi nhóm dữ liệu cần có ít nhất: chủ sở hữu chịu trách nhiệm, mục đích, nguồn sinh, khả năng tái tạo, sự kiện bắt đầu tính thời hạn, chính sách đã được duyệt và các điều kiện bảo toàn. Phân loại nhầm phải dẫn đến giữ nguyên hiện trạng để làm rõ, không phải xử lý theo phỏng đoán.

| Nhóm dữ liệu | Ví dụ trong ứng dụng Python giả định | Câu hỏi quyết định | Yêu cầu quản lý |
|---|---|---|---|
| Dữ liệu nguồn có thẩm quyền | Bản ghi nghiệp vụ đã được chấp nhận | Có phải nguồn duy nhất xác định trạng thái nghiệp vụ? | Chính sách theo loại hồ sơ; không áp dụng hạn chung của dữ liệu tạm |
| Dữ liệu người dùng đã gửi thành công | Tài liệu đầu vào đã được tiếp nhận | Hệ thống đã cam kết lưu hoặc cho tải lại chưa? | Chủ sở hữu nghiệp vụ, kiểm soát truy cập và cam kết lưu trữ rõ ràng |
| Dữ liệu làm việc của tác vụ | Mảnh tính toán cho báo cáo chưa hoàn tất | Tác vụ còn sử dụng hay cần phục hồi từ đây không? | Gắn mã tác vụ, hạn kích thước, trạng thái hoàn tất và thời điểm kết thúc |
| Kết quả dẫn xuất | Bản xuất tổng hợp từ dữ liệu nguồn | Có thể tái tạo đúng phiên bản nguồn và tham số cũ không? | Lưu quan hệ nguồn, phiên bản xử lý và điều kiện tái tạo |
| Bộ nhớ đệm | Kết quả tra cứu có thể tính lại | Nguồn gốc còn tồn tại và có thể truy cập không? | Hạn dung lượng và thời hạn sử dụng; không dùng làm nguồn duy nhất |
| Nhật ký chẩn đoán | Sự kiện lỗi đã giảm thiểu nội dung nhạy cảm | Có liên quan một sự cố đang điều tra không? | Ngân sách dung lượng, thời hạn và cơ chế đánh dấu bảo toàn |
| Hồ sơ kiểm toán | Bằng chứng ai phê duyệt thay đổi chính sách | Cần giải thích hoặc chứng minh quyết định nào? | Chính sách riêng, hạn chế sửa đổi, truy vết được người chịu trách nhiệm |
| Bản sao phục hồi | Tập bản sao được quản lý như một bộ | Có bản khác phụ thuộc vào thành phần này không? | Theo chuỗi phụ thuộc, khả năng phục hồi và yêu cầu bảo toàn |

Một đối tượng có thể thuộc nhiều mối quan tâm. Ví dụ, nhật ký chẩn đoán đang phục vụ điều tra vẫn là nhật ký nhưng có thêm trạng thái **phải bảo toàn**. Nhãn bảo toàn có ưu tiên cao hơn thời hạn thông thường.

### 1.2. Phân biệt bốn cơ chế thường bị đánh đồng

- **Giới hạn dung lượng:** lượng tài nguyên được phép sử dụng, tính theo byte, số đối tượng hoặc hạn mức khác.
- **Luân chuyển:** chia dòng dữ liệu, chẳng hạn nhật ký, thành các phần có thể quản lý. Chia thành nhiều phần không tự chứng minh rằng phần cũ được phép loại bỏ.
- **Thời hạn lưu giữ:** quy tắc được phê duyệt về thời gian giữ và mốc bắt đầu tính; có thể gồm cả thời gian tối thiểu lẫn thời điểm cần đánh giá lại.
- **Bảo toàn hồ sơ:** ngăn thay đổi hoặc loại bỏ khi còn nghĩa vụ, tranh chấp, điều tra, phụ thuộc hoặc thông tin chưa rõ.

Bản sao lưu phục vụ phục hồi cũng không thay thế toàn bộ hồ sơ kiểm toán. Một bên trả lời “có thể khôi phục trạng thái nào?”, bên kia trả lời “vì sao quyết định này hợp lệ?”.

## 2. Lập ngân sách dung lượng có giới hạn

### 2.1. Đo đúng phạm vi tài nguyên

Lập ngân sách riêng cho từng vùng tài nguyên độc lập: dữ liệu bền vững, vùng làm việc, nơi giữ bản sao và kho đối tượng nếu có. Không cộng dung lượng trống ở nơi này để bù thiếu hụt ở nơi khác khi chưa có phương án kiến trúc được phê duyệt. Nếu nhiều tiến trình cùng chia sẻ một vùng, ngân sách của chúng phải được cộng tại vùng đó.

Đối với một ứng dụng có hạn mức riêng, dung lượng danh nghĩa của thiết bị chưa chắc là phần ứng dụng được quyền dùng. Theo dõi cả giới hạn hiệu lực, phần đã dùng, số đối tượng hoặc inode nếu nền tảng có giới hạn này, và độ mới của số đo. Trong kế hoạch, số đo cũ hoặc thiếu phải được ghi rõ thay vì coi bằng không.

Trong Python 3.13, `shutil.disk_usage` cung cấp các trường `total`, `used`, `free` theo byte cho vị trí được chỉ định. Đây không phải bảng phân loại dữ liệu theo nghiệp vụ. Bài học chỉ dùng bảng số liệu tĩnh, không gọi API này. [Tài liệu Python 3.13 về thống kê dung lượng](https://docs.python.org/3.13/library/shutil.html#shutil.disk_usage).

Quy ước đơn vị của toàn bộ ví dụ: 1 MiB = 2²⁰ byte; 1 GiB = 2³⁰ byte. Không trộn số đo GB thập phân với GiB trong cùng phép cộng.

### 2.2. Mô hình ngân sách

Dùng các đại lượng sau, cùng tính theo GiB trừ khi được ghi khác:

| Ký hiệu | Ý nghĩa |
|---|---|
| C | Giới hạn dung lượng hiệu lực đã được xác nhận cho phạm vi đang xét |
| U₀ | Dung lượng nền tại thời điểm chụp số liệu |
| g | Tốc độ tăng ròng ước lượng của dung lượng nền, theo GiB/ngày |
| H | Chân trời lập kế hoạch, theo ngày |
| B | Phần tăng thêm tối đa của công việc đồng thời, chưa có trong U₀ |
| P | Phần tăng thêm của công việc theo kế hoạch, chưa có trong U₀ hoặc B |
| R | Phần dự phòng không cấp cho công việc thông thường |

Điều kiện ngân sách:

**U₀ + g × H + B + P + R ≤ C**

Đây là mô hình lập kế hoạch có giả định, không phải cam kết rằng ứng dụng sẽ không gặp lỗi lưu trữ. Cần nêu rõ cửa sổ đo, độ tin cậy của g và các đỉnh có thể cùng xảy ra. Nếu U₀ đã gồm một phần dữ liệu tạm, B chỉ được tính phần tăng thêm so với thời điểm đó, tránh đếm hai lần.

Dùng tăng trưởng **ròng** khi đã có số liệu đáng tin cậy về lượng giữ lại và lượng giảm hợp lệ. Nếu chưa có bằng chứng rằng một quy trình vòng đời hoàn tất, không trừ phần “dự định sẽ giảm” khỏi dự báo. Tốc độ trung bình cũng không thay thế ngân sách cho một đỉnh ngắn hạn.

### 2.3. Ví dụ tĩnh: nhóm ứng dụng báo cáo

Nhóm minh họa sở hữu bộ dữ liệu giả lập và phân tích một vùng lưu trữ giả định có C = 128 GiB. Tại thời điểm chụp, không có tác vụ đang dùng phần dung lượng tăng thêm B và P.

| Thành phần nền | Dung lượng hiện có |
|---|---:|
| Dữ liệu nghiệp vụ giả lập và chỉ mục | 42 GiB |
| Đầu vào đã được chấp nhận | 12 GiB |
| Nhật ký chẩn đoán và hồ sơ kiểm toán | 8 GiB |
| Bộ nhớ đệm đã tồn tại | 4 GiB |
| Thành phần khác đã kiểm kê | 2 GiB |
| **U₀** | **68 GiB** |

Các giả định đã thống nhất cho bài toán:

- H = 10 ngày; g = 1,5 GiB/ngày.
- Tối đa 5 tác vụ báo cáo đồng thời. Mỗi tác vụ được dự toán tối đa 0,6 GiB cho mỗi bản làm việc, với 2 bản cùng tồn tại: phần tăng thêm là 5 × 0,6 × 2 = 6 GiB.
- Phần đầu vào đang tiếp nhận có ngân sách tăng thêm tổng cộng 4 GiB trên cùng vùng.
- Do đó B = 6 + 4 = 10 GiB. Đây là giới hạn tổng hợp, không phải 4 GiB cho mỗi yêu cầu.
- Một công việc kiểm tra bản lưu đã được đưa vào kế hoạch có phần tăng thêm P = 6 GiB.
- R = 24 GiB là dự phòng do nhóm chọn cho ví dụ, không phải tỷ lệ chuẩn áp dụng mọi hệ thống.
- B và P được giả định có thể chồng lấp; các phần trên không trùng với U₀ hoặc phần tăng trưởng g × H.

Tổng nhu cầu có dự phòng tại ngày thứ 10:

**68 + 1,5 × 10 + 10 + 6 + 24 = 123 GiB**

Ngân sách còn 128 − 123 = **5 GiB ngoài phần dự phòng**. Nếu các đỉnh xảy ra như giả định, dữ liệu chiếm 99 GiB; phần trống là 29 GiB, gồm 24 GiB dự phòng và 5 GiB chênh lệch ngân sách. Không diễn giải 29 GiB này thành toàn bộ phần có thể cấp thêm.

### 2.4. Chân trời phản ứng và độ nhạy

Với g > 0, số ngày ước lượng trước khi chạm biên dự phòng, sau khi đã dành chỗ cho B và P, là:

**T = (C − R − U₀ − B − P) / g**

Trong ví dụ: T = (128 − 24 − 68 − 10 − 6) / 1,5 ≈ **13,3 ngày**. Nếu cần 3 ngày để hoàn tất một thay đổi dung lượng được duyệt, quyết định phải được khởi động trước khoảng ngày thứ 10,3, và sớm hơn nếu số liệu bất định. Không chờ đến lúc chỉ còn một ngày dung lượng.

Nếu tử số không dương, ngân sách đã không còn đủ biên dự phòng cho đỉnh giả định. Nếu g bằng không hoặc âm, không dùng phép chia để tuyên bố “an toàn vô hạn”; vẫn kiểm tra đỉnh, thay đổi chính sách và tốc độ tăng mới.

| Kịch bản độc lập | Tổng nhu cầu gồm R tại H = 10 | Kết luận trên giấy |
|---|---:|---|
| Cơ sở: g = 1,5; B = 10; P = 6 | 123 GiB | Còn 5 GiB ngoài dự phòng |
| Chỉ đổi g thành 2,5 GiB/ngày | 133 GiB | Thiếu 5 GiB so với giới hạn 128 GiB |
| Chỉ đổi giới hạn hiệu lực C thành 110 GiB | 123 GiB | Thiếu 13 GiB; dung lượng danh nghĩa 128 GiB không giải quyết hạn mức này |

Ba hàng là các ca độc lập, không cộng dồn. Biện pháp được đưa ra để xét duyệt có thể là điều chỉnh quy mô công việc không thiết yếu, thay đổi lịch để tránh chồng đỉnh có bằng chứng, hoặc tăng dung lượng được cấp. Không coi hạ mức dự phòng hay rút ngắn hạn lưu giữ là một “phép sửa số” mặc định.

Ngoài byte, giả sử cùng phạm vi có giới hạn 100.000 đối tượng, hiện có 60.000, tăng 1.000/ngày, phần đỉnh tăng thêm 5.000 và dự phòng 10.000. Tại H = 10: 60.000 + 10.000 + 5.000 + 10.000 = **85.000**, còn 15.000 ngoài dự phòng. Cả ràng buộc số lượng và dung lượng đều phải đạt; đạt một ràng buộc không thay thế ràng buộc còn lại.

## 3. Kiểm soát nguồn phát sinh trong thiết kế ứng dụng Python

Một ngân sách chỉ có ý nghĩa khi thiết kế ứng dụng có giới hạn tương ứng. Bản thiết kế cần chỉ rõ ai chịu trách nhiệm cho mỗi giới hạn, cách quan sát và điều gì xảy ra khi không thể nhận thêm công việc.

| Nguồn phát sinh | Giới hạn cần mô tả | Dữ liệu cần giữ để giải thích quyết định |
|---|---|---|
| Công cụ dòng lệnh tạo báo cáo | Kích thước đầu vào, số bản trung gian, số lần thử lại | Mã công việc, trạng thái và nguồn để tái tạo |
| API tiếp nhận dữ liệu | Kích thước mỗi đầu vào và ngân sách tổng đầu vào đang xử lý | Mã yêu cầu, mức đã dự trù, kết quả tiếp nhận |
| Tiến trình web WSGI hoặc ASGI | Tổng công việc đồng thời trên cùng vùng lưu trữ | Số lượng công việc đang giữ tài nguyên, không chỉ số tiến trình |
| Tác vụ nền | Số tác vụ đồng thời, hạn số lần thử lại, ngân sách mỗi tác vụ | Mã tác vụ gốc để không tính mỗi lần thử như một nghiệp vụ mới |
| Xuất dữ liệu | Số kết quả còn hiệu lực, kích thước tối đa, thời hạn đã được duyệt | Phiên bản dữ liệu nguồn, tham số và chủ sở hữu kết quả |
| Cơ sở dữ liệu và bản sao | Phần tăng trưởng nền, chỉ mục, không gian làm việc và bản sao được quản lý | Quan hệ phụ thuộc và bằng chứng về khả năng phục hồi |

Tăng số worker mà không thay đổi hạn tổng có thể làm thay đổi mức cạnh tranh tài nguyên. Khi đổi mô hình triển khai, rà lại tổng số bản làm việc có thể cùng tồn tại. Không suy ra hạn dung lượng chỉ từ việc mã xử lý là đồng bộ hay bất đồng bộ.

Trong thiết kế, một công việc chỉ nên được nhận khi còn đủ phần ngân sách đã dành cho loại công việc đó. Nhiều bên cùng nhìn một số đo trống không đồng nghĩa mỗi bên đều được dùng toàn bộ phần trống. Cần cơ chế quản lý phần đã dự trù ở phạm vi chia sẻ, cùng cách thu hồi phần dự trù khi công việc kết thúc hoặc được xác nhận không còn hoạt động.

Việc gọi một đối tượng là “tái tạo được” cũng cần kiểm chứng: còn nguồn đúng phiên bản, còn phiên bản chương trình và tham số, chi phí tái tạo chấp nhận được, quyền truy cập hợp lệ. Một cache không còn nguồn tái tạo phải được đánh giá lại, không tự động giữ cách phân loại cũ.

### Liên hệ thư viện chuẩn, không phải hướng dẫn thực thi

Theo tài liệu Python 3.13:

- `TemporaryFile` và `TemporaryDirectory` hỗ trợ quản lý theo ngữ cảnh và dọn dẹp tự động.
- `mkstemp` và `mkdtemp` để bên gọi chịu trách nhiệm dọn dẹp.
- `SpooledTemporaryFile` có thể chuyển từ bộ nhớ xuống đĩa khi vượt `max_size` hoặc khi gọi `fileno`; vì thế không nên mặc định nó luôn chỉ dùng RAM.

Các đặc tính này được đối chiếu từ [tài liệu `tempfile` của Python 3.13](https://docs.python.org/3.13/library/tempfile.html). Chọn công cụ quản lý tệp tạm không thay thế ngân sách, phân loại hay cơ chế nhận biết công việc còn hoạt động. Bài học không minh họa việc tạo hoặc dọn tệp.

Đối với nhật ký, tài liệu Python 3.13 mô tả `RotatingFileHandler` dùng `maxBytes` và `backupCount` cho luân chuyển theo kích thước; nếu một trong hai bằng 0 thì không có luân chuyển. Đây là thông tin về cơ chế thư viện, không phải phê duyệt thời hạn lưu giữ. [Tài liệu Python 3.13 về `RotatingFileHandler`](https://docs.python.org/3.13/library/logging.handlers.html#logging.handlers.RotatingFileHandler).

## 4. Thiết kế chính sách lưu giữ và luồng phê duyệt

### 4.1. Một chính sách cần đủ điều kiện, không chỉ có số ngày

Mỗi chính sách nên xác định:

1. **Phạm vi:** loại dữ liệu, chủ sở hữu, các bản sao và dữ liệu dẫn xuất thuộc diện áp dụng.
2. **Mục đích và căn cứ:** tại sao cần giữ; bộ phận nào xác nhận yêu cầu nghiệp vụ hoặc yêu cầu liên quan.
3. **Mốc tính hạn:** sự kiện kết thúc tác vụ, hoàn tất cung cấp kết quả hay một sự kiện nghiệp vụ khác; múi giờ thống nhất.
4. **Thời hạn và ngoại lệ:** trường hợp giữ tối thiểu, hạn đánh giá lại và yêu cầu bảo toàn được ưu tiên.
5. **Điều kiện phụ thuộc:** công việc còn hoạt động, chuỗi bản sao, khả năng tái tạo và cam kết với người dùng.
6. **Thẩm quyền:** ai duyệt chính sách, ai xác nhận hồ sơ thuộc phạm vi, ai được phép thực hiện thay đổi riêng biệt.
7. **Bằng chứng:** phiên bản chính sách, quyết định, phạm vi phê duyệt, thời điểm hiệu lực và người chịu trách nhiệm.
8. **Rà soát:** khi đổi loại dữ liệu, mục đích sử dụng, chức năng, nơi lưu hoặc yêu cầu bảo toàn.

Mốc “sửa đổi gần nhất” của một đối tượng không tự thay thế ngày của sự kiện nghiệp vụ. Sao chép hoặc di chuyển có thể làm metadata kỹ thuật khác với mốc mà chính sách cần. Nếu thiếu sự kiện bắt đầu tính hạn, kết quả là **chưa đủ dữ kiện**, không phải “coi là quá hạn”.

### 4.2. Bảng chính sách giả định

Bảng sau chỉ phục vụ bài học, không phải thời hạn pháp lý hoặc khuyến nghị cho dữ liệu thực tế. Nhóm giả định đã duyệt các phiên bản chính sách nêu trong bảng; việc duyệt chính sách không đồng nghĩa đã cho phép một hành động trên từng hồ sơ.

| Mã chính sách | Loại dữ liệu | Mốc bắt đầu | Hạn để đánh giá lại | Chủ sở hữu và bên xác nhận | Điều kiện không được bỏ qua |
|---|---|---|---|---|---|
| TMP-V1 | Bản làm việc báo cáo tái tạo được | Tác vụ được xác nhận hoàn tất | 24 giờ | Nhóm ứng dụng; người phụ trách dữ liệu | Không còn tác vụ dùng; nguồn tái tạo còn đủ; không có yêu cầu bảo toàn |
| EXP-V1 | Kết quả xuất dẫn xuất | Hoàn tất cung cấp kết quả | 7 ngày | Chủ sở hữu tính năng; chủ sở hữu dữ liệu | Cam kết truy xuất đã kết thúc; nguồn và phiên bản còn đủ |
| DIAG-V1 | Nhật ký chẩn đoán | Sự kiện được ghi nhận | 14 ngày | Nhóm vận hành; bên phụ trách sự cố khi có liên quan | Hồ sơ phục vụ điều tra phải được bảo toàn |
| AUD-V1 | Hồ sơ quyết định kiểm toán của bài tập | Quyết định có hiệu lực | 180 ngày | Chủ sở hữu kiểm soát; bên xác nhận yêu cầu lưu | Không dùng hạn nhật ký chẩn đoán cho nhóm này |
| BAK-V1 | Thành phần của bộ bản sao phục hồi | Bộ bản sao hoàn tất | 28 ngày | Chủ sở hữu phục hồi; chủ sở hữu dữ liệu | Phải làm rõ chuỗi phụ thuộc và khả năng phục hồi |
| SRC-V1 | Dữ liệu nguồn có thẩm quyền | Theo sự kiện nghiệp vụ của từng loại hồ sơ | Chưa ấn định một hạn chung | Chủ sở hữu nghiệp vụ | Không áp dụng TMP-V1 chỉ vì hồ sơ ít được truy cập |

Với cache chưa có chủ sở hữu hoặc chính sách, không mượn hạn 24 giờ của TMP-V1. Cần hoàn tất phân loại và phê duyệt trước.

### 4.3. Từ đến hạn đến quyết định hợp lệ

Luồng đánh giá trên giấy:

**Đã kiểm kê → Đã phân loại → Đến hạn đánh giá → Kiểm tra bảo toàn và phụ thuộc → Đề xuất có phạm vi → Chờ phê duyệt riêng**

Nhánh **bảo toàn hoặc chưa rõ** có thể xuất hiện ở bất kỳ bước nào và dừng việc đề xuất xử lý tiếp. Bài học kết thúc ở quyết định đánh giá; không có bước thực thi loại bỏ.

```mermaid
flowchart TD
    A["Kiểm kê hồ sơ tĩnh"] --> B{"Định danh và quyền quản lý rõ?"}
    B -->|Không| H["Giữ nguyên và làm rõ dữ kiện"]
    B -->|Có| C{"Có yêu cầu bảo toàn?"}
    C -->|Có| I["Bảo toàn và ghi người chịu trách nhiệm"]
    C -->|Không| D{"Không còn tác vụ dùng; nguồn và phụ thuộc phù hợp?"}
    D -->|Không| H
    D -->|Có| E{"Đúng chính sách và mốc sự kiện?"}
    E -->|Không| H
    E -->|Có| F{"Đã đến hạn đánh giá?"}
    F -->|Không| J["Tiếp tục giữ theo chính sách"]
    F -->|Có| K["Lập đề xuất có phạm vi"]
    K --> L["Chờ phê duyệt riêng, chưa thay đổi dữ liệu"]
    H --> M["Ghi kết luận và bằng chứng trên phiếu rà soát"]
    I --> M
    J --> M
    L --> M
```

Áp dụng thứ tự kiểm tra:

1. Xác nhận đối tượng thuộc quyền quản lý của nhóm và có định danh rõ ràng.
2. Kiểm tra yêu cầu bảo toàn; nếu có thì giữ nguyên và ghi người chịu trách nhiệm rà lại yêu cầu này.
3. Kiểm tra nguồn, công việc còn hoạt động và quan hệ phụ thuộc; nếu chưa rõ thì giữ nguyên.
4. Kiểm tra chính sách đúng loại, đúng phiên bản và đúng mốc thời gian.
5. Chỉ khi đủ dữ kiện mới lập đề xuất riêng, nêu chính xác phạm vi và người phê duyệt cần thiết.

Phê duyệt có phạm vi, không phải một dấu “đã duyệt” dùng vĩnh viễn. Nếu danh mục hoặc yêu cầu bảo toàn thay đổi sau khi lập đề xuất, quyết định cũ cần được đánh giá lại. Không dùng việc thiết bị gần đầy để bỏ qua một bước phê duyệt.

## 5. Sản phẩm mẫu: Đối chiếu trên sổ hồ sơ tổng hợp tĩnh

Ảnh chụp đánh giá của bài tập là **2025-03-10 lúc 00:00 UTC**, cố định cho mọi phép so sánh trong phần này. Độ tuổi dưới đây đã được tính từ đúng sự kiện của chính sách, không tính theo thời gian hiện tại. Mỗi hàng là một hồ sơ tổng hợp độc lập; kích thước chỉ dùng để mô tả kiểm kê, không đại diện dữ liệu thật.

| Mã hồ sơ | Phân loại | Kích thước | Tuổi từ sự kiện | Chính sách | Tình trạng cần xét |
|---|---|---:|---:|---|---|
| SYN-001 | Bản làm việc báo cáo | 8 MiB | 36 giờ từ hoàn tất | TMP-V1 | Chủ sở hữu rõ; tác vụ đã kết thúc; tái tạo được; không có yêu cầu bảo toàn; chưa duyệt đề xuất riêng |
| SYN-002 | Bản làm việc báo cáo | 6 MiB | 40 giờ từ hoàn tất | TMP-V1 | Có yêu cầu bảo toàn đang hiệu lực |
| SYN-003 | Cache chưa xác minh | 12 MiB | 48 giờ từ lần tạo | Chưa xác định | Chưa rõ chủ sở hữu và nguồn tái tạo |
| SYN-004 | Kết quả xuất | 10 MiB | 6 ngày từ cung cấp | EXP-V1 | Còn trong hạn; không có yêu cầu bảo toàn |
| SYN-005 | Nhật ký chẩn đoán | 4 MiB | 15 ngày từ sự kiện | DIAG-V1 | Đang là bằng chứng của một sự cố giả định |
| SYN-006 | Thành phần bản sao | 20 MiB | 35 ngày từ hoàn tất bộ | BAK-V1 | Chưa xác nhận liệu bản sao khác có phụ thuộc |
| SYN-007 | Dữ liệu nguồn nghiệp vụ | 16 MiB | 90 ngày từ sự kiện nghiệp vụ | SRC-V1 | Chưa có hạn chung cho loại hồ sơ này |
| SYN-008 | Kết quả xuất | 9 MiB | 9 ngày từ cung cấp | EXP-V1 | Đủ điều kiện nghiệp vụ và tái tạo; chưa có phê duyệt đề xuất riêng |

### Kết quả đánh giá, không phải kết quả thay đổi dữ liệu

| Mã hồ sơ | Quyết định trên sổ | Lý do và bước tiếp theo |
|---|---|---|
| SYN-001 | Có thể lập đề xuất để duyệt | Vượt 24 giờ, dữ kiện đủ; vẫn giữ nguyên trong bài tập |
| SYN-002 | Bảo toàn | Yêu cầu bảo toàn có ưu tiên hơn tuổi 40 giờ |
| SYN-003 | Giữ nguyên, làm rõ phân loại | 48 giờ từ lần tạo không phải một chính sách; cần chủ sở hữu xác nhận |
| SYN-004 | Tiếp tục giữ | Chưa đến mốc 7 ngày của EXP-V1 |
| SYN-005 | Bảo toàn | Quá hạn thông thường không làm mất giá trị bằng chứng của sự cố |
| SYN-006 | Giữ nguyên, làm rõ phụ thuộc | Không được đánh giá một thành phần bản sao tách rời cả bộ |
| SYN-007 | Giữ theo trách nhiệm dữ liệu nguồn | Không được chuyển thành dữ liệu tạm vì ít truy cập hoặc có tuổi cao |
| SYN-008 | Chờ phê duyệt riêng | Chính sách đã duyệt nhưng đề xuất cho hồ sơ chưa được duyệt |

Tổng kích thước các hàng là 85 MiB. Sau đánh giá, **không có dung lượng nào được ghi nhận là đã thu hồi**; cả tám hồ sơ vẫn giữ nguyên. Ngay cả SYN-001 và SYN-008 cũng mới ở trạng thái đề xuất hoặc chờ duyệt. Không đưa 17 MiB của hai hồ sơ này vào phần trống của ngân sách dung lượng.

### Phiếu kết quả hoàn chỉnh REV-SYN-01

Đầu vào của phiếu là tám hàng kiểm kê và các chính sách giả định ở trên. Người học đóng vai nhóm học tập sở hữu sổ, đi từ kiểm kê qua đối chiếu điều kiện đến bàn giao kết quả rà soát. Sản phẩm là phiếu quyết định tĩnh dưới đây cùng bảng kết quả từng hồ sơ, không phải chương trình hay yêu cầu thực thi.

| Trường của phiếu | Giá trị đã hoàn tất |
|---|---|
| Mã và phạm vi | REV-SYN-01; chỉ SYN-001 đến SYN-008 thuộc nhóm học tập |
| Mốc đối chiếu | 2025-03-10 lúc 00:00 UTC; dùng tuổi từ sự kiện đã cho |
| Căn cứ | TMP-V1, EXP-V1, DIAG-V1, BAK-V1, SRC-V1; SYN-003 chưa xác định chính sách |
| Kết quả kiểm kê | 8 hồ sơ; tổng 85 MiB; từng kết luận nằm trong bảng kết quả ở trên |
| Kết luận vòng đời | 2 hồ sơ bảo toàn: SYN-002, SYN-005; 2 hồ sơ cần làm rõ: SYN-003, SYN-006; SYN-004 tiếp tục giữ; SYN-007 giữ theo trách nhiệm dữ liệu nguồn |
| Đề xuất và phê duyệt | SYN-001 có thể lập đề xuất; SYN-008 chờ duyệt riêng; không có phê duyệt thay đổi nào trong ca này |
| Phân công rà lại | Nhóm ứng dụng rà SYN-001, SYN-002; người phụ trách dữ liệu làm rõ SYN-003; chủ sở hữu tính năng rà SYN-004, SYN-008; bên phụ trách sự cố rà SYN-005; chủ sở hữu phục hồi rà SYN-006; chủ sở hữu nghiệp vụ rà SYN-007 |
| Dung lượng ghi nhận đã thu hồi | 0 MiB; không có thay đổi dữ liệu, không có số đo mới để ghi nhận phần khả dụng |
| Điểm dừng | Bàn giao phiếu và các câu hỏi còn mở; giữ nguyên cả tám hồ sơ |

**Ba lựa chọn thiết kế cần giải thích được:**

1. **Cố định ảnh chụp và mốc nghiệp vụ:** giúp người đọc tái kiểm tra tuổi hồ sơ mà không bị ngày hiện tại hay metadata sao chép làm lệch kết luận.
2. **Xét bảo toàn và phụ thuộc trước kết luận theo tuổi:** SYN-002, SYN-005 không bị đưa sang đề xuất chỉ vì quá hạn; SYN-006 cũng dừng khi chuỗi bản sao chưa rõ.
3. **Tách trạng thái quyết định khỏi hạch toán dung lượng:** phiếu nêu cả đề xuất lẫn 0 MiB thu hồi để không biến 17 MiB chưa được thay đổi thành phần trống. Sổ 85 MiB là ca độc lập, không cộng vào hoặc trừ khỏi mô hình 128 GiB ở mục 2.

**Nhánh ngoại lệ độc lập:** Nếu khi bàn giao phát hiện nguồn tái tạo của SYN-008 không còn đúng phiên bản, ghi thêm kết luận mới “giữ nguyên, cần xác minh nguồn” kèm lý do và người phụ trách dữ liệu rà lại. Giữ lịch sử kết luận cũ, dừng việc dựa vào điều kiện tái tạo đã mất hiệu lực và vẫn ghi nhận 0 MiB thu hồi. Đây là ca biên để kiểm tra phiếu, không sửa dữ kiện của tám hàng cơ sở.

## 6. Bảo toàn hồ sơ và bằng chứng quyết định

### 6.1. Sổ kiểm kê tối thiểu

Để người khác kiểm tra được kết luận mà không cần xem nội dung nhạy cảm, sổ kiểm kê nên có:

- Định danh hồ sơ và phiên bản, phân loại, chủ sở hữu, nguồn sinh.
- Mục đích lưu, mã và phiên bản chính sách; mốc sự kiện theo múi giờ thống nhất.
- Kích thước, thời điểm đo và phạm vi tài nguyên đã tính vào ngân sách.
- Trạng thái hoạt động, nguồn tái tạo và các đối tượng phụ thuộc.
- Yêu cầu bảo toàn, người đặt yêu cầu, phạm vi và thẩm quyền xác nhận kết thúc yêu cầu.
- Mã đề xuất, trạng thái phê duyệt, người duyệt, phạm vi và thời điểm có hiệu lực.
- Lịch sử đánh giá cùng lý do, không chỉ lưu kết luận mới nhất làm mất lý do cũ.

Không cần đưa toàn bộ nội dung hồ sơ vào nhật ký đánh giá. Danh mục và bản ghi quyết định cũng phải được kiểm soát truy cập và có chính sách riêng. Không chép thông tin xác thực hoặc dữ liệu cá nhân vào bằng chứng vận hành.

### 6.2. Bảo toàn nội dung không chỉ là giữ lại một bản bất kỳ

Khi một hồ sơ có yêu cầu bảo toàn, kế hoạch cần xác định nội dung, phiên bản, metadata liên quan và quan hệ nguồn nào phải được giữ. Ghi nhận người chịu trách nhiệm, thời điểm bàn giao và kết quả kiểm tra tính toàn vẹn theo cơ chế được nhóm phê duyệt. Một giá trị kiểm tra toàn vẹn chỉ giúp đối chiếu thay đổi; tự nó không chứng minh nguồn gốc hay thẩm quyền phê duyệt.

Giới hạn quyền sửa đổi theo vai trò. Khi cần ghi chú hoặc đổi trạng thái đánh giá, giữ lịch sử quyết định thay vì sửa nội dung gốc của hồ sơ đang được bảo toàn. Việc kết thúc yêu cầu bảo toàn phải có thẩm quyền và bằng chứng riêng, sau đó mới đánh giá lại chính sách thông thường.

Không gắn cơ chế tự hết hạn không thể đáp ứng yêu cầu bảo toàn vào hồ sơ cần giữ. Phạm vi rà soát gồm cả kết quả dẫn xuất, bản sao và các bản được giữ để phục hồi. Nếu các cơ chế có xung đột, ghi thành một vấn đề cần giải quyết trong chính sách, không âm thầm chọn thời hạn ngắn nhất hoặc dài nhất.

### 6.3. Phân biệt kết quả logic và dung lượng khả dụng

Số hồ sơ “đến hạn đánh giá” không phải số hồ sơ đã được phép thay đổi. Số byte của hồ sơ đã được phê duyệt cũng chưa phải số byte khả dụng có thể đưa vào kế hoạch. Chỉ cập nhật ngân sách dựa trên trạng thái được xác minh và số đo phù hợp; đặc biệt không suy ra thay đổi không gian lưu trữ cơ sở dữ liệu từ số lượng bản ghi trên sổ.

Đối với dữ liệu cơ sở dữ liệu và bản sao, việc quản lý không gian thuộc quy trình của hệ quản trị và quy trình phục hồi đã được duyệt. Không coi tệp nội bộ là dữ liệu tạm chỉ vì kích thước lớn. Bài học không đưa ra thao tác chỉnh sửa các thành phần này.

## 7. Theo dõi và phản ứng mà không đánh đổi việc bảo toàn

Một báo cáo vận hành hữu ích cần có cả sức khỏe dung lượng lẫn tình trạng vòng đời:

| Chỉ báo | Ý nghĩa | Cách diễn giải trong cuộc rà soát |
|---|---|---|
| Phần trống ngoài R sau khi dự trù đỉnh | Dư địa của kế hoạch | Âm nghĩa là kế hoạch không đủ biên, không phải được phép dùng hồ sơ cần giữ |
| Tốc độ tăng ròng theo loại dữ liệu | Nguồn làm dự báo thay đổi | So sánh g với giả định, ghi cả độ mới và bất định |
| Số công việc đang giữ phần dự trù | Mức chồng lấp thực tế | Rà lại B khi tăng worker hoặc tăng số lần thử |
| Số lượng đối tượng hoặc inode | Ràng buộc không thể hiện bằng GiB | Nhiều đối tượng nhỏ có thể làm ngân sách số lượng căng trước ngân sách byte |
| Dung lượng chưa có chủ sở hữu | Khoảng trống trách nhiệm | Phải phân loại; không xếp mặc định vào phần có thể thu hồi |
| Hồ sơ đến hạn nhưng đang bảo toàn | Nhu cầu lưu có ngoại lệ | Đưa vào dự báo, không đếm như dung lượng sắp giảm |
| Đề xuất chờ phê duyệt và tuổi chờ | Điểm nghẽn quy trình | Chuyển đúng người có thẩm quyền, không bỏ qua phê duyệt |
| Độ mới số liệu | Mức tin cậy của quyết định | Số đo quá cũ làm tăng bất định; không coi kế hoạch cũ vẫn đúng |

Trong ví dụ 128 GiB, ngưỡng cảnh báo cần gắn với thời gian thực hiện thay đổi 3 ngày và sai số dự báo, không chỉ một tỷ lệ phần trăm dùng chung. Trên giấy, nhóm có thể chọn một mốc rà soát sớm hơn ngày thứ 10,3 để còn thời gian phản ứng. Mốc này là kết quả giả định của bài toán, không phải lịch vận hành thực tế.

Một bản đề xuất phản ứng nên nêu: số liệu nào đang sai khác, vùng tài nguyên nào bị giới hạn, công việc không thiết yếu nào có thể được xét điều chỉnh, nhu cầu cấp thêm bao nhiêu và ai phê duyệt. Hồ sơ đang được bảo toàn được giữ trong dự báo. Không đề xuất bỏ hồ sơ kiểm toán hay bằng chứng sự cố để làm đẹp chỉ số dung lượng.

Không thử chính sách bằng cách làm đầy bộ nhớ hoặc đĩa. Đối chiếu ngân sách, bảng trạng thái và trường hợp biên bằng dữ liệu tĩnh đã đủ để phát hiện những sai lầm logic của bài học này.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cộng toàn bộ dữ liệu làm việc vào B dù U₀ đã gồm phần đó | Đếm trùng làm sai dự báo và che mất định nghĩa phần tăng thêm | Ghi thời điểm chụp U₀, đối chiếu từng phần của B; chỉ cộng phần chưa có trong nền |
| Dùng dung lượng danh nghĩa 128 GiB dù ứng dụng chỉ được cấp 110 GiB | Nhầm tổng thiết bị với giới hạn hiệu lực; ca nhu cầu 123 GiB bị kết luận sai là đạt | Dùng C = 110 GiB trong ca độc lập đó; ghi thiếu 13 GiB và yêu cầu xét lại kế hoạch |
| Chuyển mọi hồ sơ quá hạn sang đề xuất bất kể yêu cầu giữ | Đánh đồng tuổi với thẩm quyền, bỏ sót bằng chứng sự cố hoặc yêu cầu bảo toàn | Đối chiếu trạng thái trước; SYN-002 và SYN-005 phải bảo toàn dù vượt hạn thông thường |
| Coi cache luôn tái tạo được vì tên phân loại không đổi | Nguồn hoặc phiên bản đã mất khiến bản dẫn xuất có thể trở thành bản duy nhất | Xác nhận nguồn, phiên bản, tham số và quyền truy cập; nếu thiếu thì giữ nguyên và rà lại phân loại |
| Xem luân chuyển nhật ký là chính sách lưu giữ đã được duyệt | Cơ chế chia phần không xác định nghĩa vụ giữ hay ngoại lệ sự cố | Ghi chính sách DIAG-V1 và trạng thái bảo toàn riêng; cấu hình luân chuyển không thay thế phê duyệt |
| Trừ 17 MiB đề xuất khỏi ngân sách ngay khi lập phiếu | Lẫn quyết định trên sổ với thay đổi đã xác minh; dự báo dư phần trống không tồn tại | Giữ “đã thu hồi = 0 MiB” trong ca SYN; không trừ hồ sơ chờ duyệt khỏi U₀ hoặc tăng phần khả dụng |

## Bài thực hành

Các bài dưới đây là bài tập đối chiếu trên giấy, chỉ dùng dữ kiện tĩnh của bài học; không tạo tệp dữ liệu, không chạy lệnh và không thực hiện thay đổi vòng đời.

### Đề bài

Sử dụng đúng ca cơ sở C = 128 GiB, U₀ = 68 GiB, g = 1,5 GiB/ngày, H = 10 ngày, P = 6 GiB, R = 24 GiB; B gồm 5 tác vụ × 0,6 GiB × 2 bản và 4 GiB đầu vào đang tiếp nhận. Mỗi câu thay đổi dữ kiện độc lập, không cộng dồn với câu khác.

1. Nếu chỉ đổi g thành 2,5 GiB/ngày, kế hoạch có đủ dung lượng và dự phòng không? Thiếu hoặc dư bao nhiêu? Đầu ra: một phép tính tổng và kết luận đạt hoặc thiếu hụt so với C.
2. Nếu chỉ tăng số tác vụ đồng thời từ 5 lên 8, giữ nguyên các dữ kiện khác, B mới và chênh lệch ngân sách là bao nhiêu? Vì sao không nên coi kết quả đạt là lý do để bỏ phần dự phòng? Đầu ra: B mới, tổng nhu cầu, phần chênh lệch ngoài R và một nhận xét về biên an toàn.
3. Trong sổ SYN-001 đến SYN-008, hồ sơ nào cần bảo toàn vì yêu cầu giữ hoặc bằng chứng sự cố? Tuổi vượt hạn có thay đổi kết luận đó không? Đầu ra: danh sách mã cần bảo toàn với lý do, đồng thời phân biệt hồ sơ phải giữ vì thiếu xác minh.
4. Một người đề nghị ghi nhận ngay 17 MiB từ SYN-001 và SYN-008 là đã thu hồi. Đề nghị này sai ở đâu? Đầu ra: một dòng hạch toán đúng và hai loại bằng chứng còn thiếu, nêu rõ điều mà phê duyệt chính sách chưa chứng minh.
5. Nếu nguồn tái tạo của SYN-008 không còn đúng phiên bản, trạng thái “đủ điều kiện tái tạo” còn hợp lệ không? Đầu ra: một phiếu bổ sung bốn trường gồm kết luận mới, lý do, người cần xác minh và dung lượng thu hồi được ghi nhận; giải thích cách giữ lịch sử phiếu cũ. Ca này độc lập với các thay đổi ở bài 1 đến bài 4.

### Phần tự đối chiếu

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Nhu cầu gồm dự phòng là 68 + 2,5 × 10 + 10 + 6 + 24 = **133 GiB**. Thiếu **5 GiB** so với 128 GiB; cần đánh giá lại phương án trước khi nhận thêm cam kết.
2. B mới = 8 × 0,6 × 2 + 4 = **13,6 GiB**. Tổng = 68 + 15 + 13,6 + 6 + 24 = **126,6 GiB**, còn **1,4 GiB ngoài dự phòng**. Đạt theo giả định nhưng biên rất nhỏ; phải xét sai số và chồng lấp, không biến R thành ngân sách thông thường.
3. **SYN-002 và SYN-005** có yêu cầu bảo toàn hoặc là bằng chứng sự cố. Quá hạn thông thường không cho phép bỏ qua trạng thái đó. SYN-003 và SYN-006 cũng phải giữ nguyên vì chưa đủ dữ kiện, nhưng lý do là thiếu xác minh, không phải một yêu cầu bảo toàn đã được nêu.
4. Hai hồ sơ mới ở mức đề xuất hoặc chờ duyệt; bài tập không có thay đổi nào. **Dung lượng đã thu hồi bằng 0**. Ngoài phê duyệt, vẫn cần xác minh kết quả và số đo thích hợp trước khi ghi nhận phần khả dụng. Dòng đúng là “đã thu hồi: 0 MiB; phạm vi: SYN-001 và SYN-008”. Còn thiếu bằng chứng phê duyệt riêng cho phạm vi này và bằng chứng kết quả cùng số đo khả dụng; phê duyệt chính sách chỉ xác nhận quy tắc, không chứng minh từng hồ sơ đã được xử lý hợp lệ.
5. **Không.** Phải đánh giá lại phụ thuộc và khả năng tái tạo; giữ nguyên hiện trạng trong khi làm rõ. Quyết định dựa trên dữ kiện đã thay đổi không còn đủ cơ sở. Phiếu bổ sung ghi: **kết luận** = giữ nguyên, cần xác minh nguồn; **lý do** = không còn nguồn đúng phiên bản; **người cần xác minh** = người phụ trách dữ liệu phối hợp chủ sở hữu tính năng; **thu hồi ghi nhận** = 0 MiB. Liên kết ghi chú mới với REV-SYN-01 và giữ nguyên kết luận trước đó trong lịch sử để giải thích vì sao quyết định đổi, không sửa hồ sơ nguồn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đạt ngân sách GiB chưa đủ để kết luận kế hoạch lưu trữ đạt yêu cầu?
2. Phần dự phòng R khác gì với chênh lệch ngân sách còn lại sau khi đã tính R?
3. Vì sao tăng trưởng ròng trung bình không thay thế được B cho đỉnh công việc đồng thời?
4. Khi g bằng không hoặc âm, vì sao không được dùng công thức T để tuyên bố an toàn vô hạn?
5. Vì sao mốc sửa đổi metadata không mặc nhiên là mốc bắt đầu hạn lưu giữ?
6. Vì sao giữ một giá trị kiểm tra toàn vẹn chưa đủ để chứng minh thẩm quyền của quyết định bảo toàn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Còn giới hạn số đối tượng hoặc inode và các vùng tài nguyên độc lập. Nhiều đối tượng nhỏ có thể đạt giới hạn số lượng trước giới hạn byte nên phải kiểm tra mọi ràng buộc liên quan.
2. R được dành riêng, không cấp cho công việc thông thường; chênh lệch là phần còn lại ngoài R sau toàn bộ dự trù. Trong ca cơ sở, 29 GiB trống gồm 24 GiB dự phòng và 5 GiB chênh lệch, không phải 29 GiB đều được cấp thêm.
3. Tăng trưởng ròng mô tả xu hướng nền theo cửa sổ đo, còn B mô tả phần tăng thêm có thể chồng lấp trong thời gian ngắn. Trung bình nhỏ vẫn có thể đi cùng đỉnh lớn nên thiếu B sẽ đánh giá thấp nhu cầu.
4. Phép chia không có ý nghĩa dự báo chạm biên theo giả định tăng đều khi g không dương. Đỉnh công việc và thay đổi tốc độ tăng vẫn có thể làm thiếu dung lượng; cần rà lại các ràng buộc thay vì kết luận vô hạn.
5. Metadata có thể đổi do sao chép hoặc di chuyển, còn chính sách gắn với sự kiện nghiệp vụ cụ thể. Thiếu sự kiện hợp lệ là thiếu dữ kiện để kết luận, không phải lý do tự chọn mốc kỹ thuật thay thế.
6. Giá trị đó chỉ hỗ trợ đối chiếu nội dung có thay đổi hay không. Nguồn gốc, người có quyền yêu cầu bảo toàn, phạm vi và phê duyệt vẫn cần bằng chứng riêng trong hồ sơ quyết định.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận phiếu chỉ dùng hồ sơ tổng hợp tĩnh thuộc nhóm học tập, không chứa nội dung cá nhân hoặc thông tin xác thực.
- [ ] Ghi C là giới hạn hiệu lực cho đúng vùng tài nguyên, không thay bằng dung lượng danh nghĩa của thiết bị.
- [ ] Thống nhất MiB, GiB và mốc chụp số liệu; ghi rõ cửa sổ đo hoặc giả định của g.
- [ ] Đối chiếu U₀, B và P để không đếm trùng; nêu rõ số tác vụ và số bản có thể cùng tồn tại.
- [ ] Tính tổng gồm R, phần chênh lệch ngoài R và giới hạn số lượng đối tượng nếu có.
- [ ] Nêu cách kết luận khi g không dương, số đo cũ hoặc tử số của công thức T không còn dương.
- [ ] Mỗi hồ sơ có chủ sở hữu, phân loại, phiên bản chính sách và mốc sự kiện; hồ sơ thiếu dữ kiện được giữ nguyên để làm rõ.
- [ ] Rà yêu cầu bảo toàn, trạng thái hoạt động, nguồn tái tạo và chuỗi phụ thuộc trước đề xuất vòng đời.
- [ ] Tách phê duyệt chính sách khỏi phê duyệt riêng; giữ lịch sử quyết định và ghi người chịu trách nhiệm cho ngoại lệ.
- [ ] Ghi nhận 0 MiB thu hồi trong ca SYN, không trừ 17 MiB chờ duyệt khỏi ngân sách và không đưa ra bước thực thi thay đổi dữ liệu.

## 8. Những điều cần mang vào lần rà soát tiếp theo

Một kế hoạch tốt nối được ba lớp: ngân sách có dự phòng, dữ liệu được phân loại đúng, và quyết định vòng đời có thẩm quyền. Dung lượng trống là tài nguyên; thời hạn lưu giữ là quy tắc; yêu cầu bảo toàn là điều kiện bắt buộc phải xét. Không lớp nào thay thế hai lớp còn lại.

Trước khi chấp nhận một thay đổi trong ứng dụng Python, cần trả lời được: dữ liệu phát sinh ở đâu trong mô hình tài nguyên, có thể cùng tồn tại bao nhiêu bản, g và B có còn đúng không, ai sở hữu dữ liệu, chính sách nào áp dụng và hồ sơ nào không được thay đổi. Nếu chưa trả lời được, giữ nguyên dữ liệu và làm rõ kế hoạch thay vì dựa vào một thao tác dọn dẹp.

Các liên hệ API trong bài đã được đối chiếu với tài liệu chính thức của Python 3.13. Các mức dung lượng, thời hạn và luồng phê duyệt là thiết kế minh họa do bài học đặt ra; không suy rộng thành mặc định của Python, WSGI, ASGI, hệ quản trị dữ liệu hoặc quy định lưu giữ thực tế.

## Tài liệu tham khảo

- [Python 3.13: `shutil.disk_usage`](https://docs.python.org/3.13/library/shutil.html#shutil.disk_usage) — Tra ý nghĩa các trường tổng, đã dùng, còn trống và đơn vị byte; không dùng số đo này để suy ra phân loại nghiệp vụ.
- [Python 3.13: `tempfile`](https://docs.python.org/3.13/library/tempfile.html) — Đối chiếu đặc tính và trách nhiệm quản lý của các loại đối tượng tạm được nêu trong bài; không thay thế chính sách lưu giữ.
- [Python 3.13: `logging.handlers.RotatingFileHandler`](https://docs.python.org/3.13/library/logging.handlers.html#logging.handlers.RotatingFileHandler) — Tra cơ chế luân chuyển theo kích thước qua `maxBytes` và `backupCount`, phân biệt với quyết định thời hạn và yêu cầu bảo toàn.
