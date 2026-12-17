# Lượng hóa hiệu năng, thông lượng và thời gian phản hồi

“Hệ thống phải nhanh” chưa đủ để lựa chọn giải pháp hoặc nghiệm thu. Màn hình có thể phản hồi trong một giây nhưng chỉ vì trả lỗi; một nhóm yêu cầu hoàn tất nhanh trong khi hàng chờ tiếp tục tăng; thời gian trung bình thấp có thể che một số người phải chờ rất lâu. BA cần diễn đạt hiệu năng bằng hành vi, điều kiện tải, phạm vi đo và mức chất lượng có thể kiểm chứng.

Bài học tập trung vào thời gian phản hồi, thông lượng và mối liên hệ với tải cùng hàng chờ. Các con số dùng trong ví dụ đều là **giả lập để luyện đặc tả**, chưa phải mức chuẩn áp dụng cho mọi hệ thống hoặc một cam kết mặc định của mô-đun.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt thời gian phản hồi phần mềm, thời gian xử lý, thời gian chờ và thông lượng.
- Viết yêu cầu hiệu năng có chức năng, tải, dữ liệu, môi trường, mốc đo cùng điều kiện đạt.
- Đọc tỷ lệ đạt, trung bình và phân vị mà không che lỗi hoặc yêu cầu chưa hoàn tất.
- Kiểm tra tốc độ nhận, tốc độ hoàn tất và tồn đọng trong cùng cửa sổ thời gian.
- Giữ đúng quy tắc nghiệp vụ khi kiểm tra tải và phân biệt bằng chứng thử với khả năng vận hành thực tế.

## 1. Những đại lượng cần gọi đúng tên

| Đại lượng | Ý nghĩa | Câu hỏi cần làm rõ |
|---|---|---|
| Thời gian phản hồi đầu cuối | Khoảng từ mốc bắt đầu ở bên gọi đến khi nhận đủ kết quả theo định nghĩa. | Tính cả mạng, hàng chờ, xử lý và phản hồi nào? |
| Thời gian xử lý ở một thành phần | Khoảng thành phần thực sự xử lý theo nguồn đo được chọn. | Có bao gồm chờ tài nguyên, gọi bên ngoài hoặc tác vụ nền không? |
| Thời gian chờ | Khoảng đối tượng chờ được xử lý trong hàng đợi cụ thể. | Hàng đợi nào, bắt đầu/kết thúc ở đâu? |
| Tốc độ gửi/nhận vào | Số yêu cầu phát ra hoặc được tiếp nhận trong một đơn vị thời gian. | Đếm lần thử, yêu cầu hợp lệ hay giao dịch nghiệp vụ độc lập? |
| Thông lượng hoàn tất | Số yêu cầu hoặc giao dịch hoàn tất trong một đơn vị thời gian. | Hoàn tất gồm lỗi hay chỉ kết quả đúng/thành công? |
| Mức đồng thời | Số người, phiên hoặc yêu cầu đang hoạt động cùng lúc theo định nghĩa. | Người đăng nhập hay yêu cầu đang chờ phản hồi? |
| Tồn đọng | Số công việc đã được nhận nhưng chưa hoàn tất ở mốc chốt. | Có tác vụ bị mất, hủy hoặc rời phạm vi cần đối chiếu không? |

Không dùng số người đăng nhập để thay tải yêu cầu. Một nghìn người có thể ít thao tác; mười người có thể gửi lượng lớn qua API. Cần hành vi, tần suất, dữ liệu và cách phân bố tải, không chỉ số tài khoản.

### Chọn mốc thời gian đúng khẳng định

Ví dụ đo phản hồi phân cấp ở bên gọi:

```text
R = thời điểm nhận đủ kết quả phân cấp − thời điểm gửi yêu cầu phân cấp
```

Đo ở máy chủ từ khi bắt đầu đến khi xử lý xong là đại lượng khác. Nó có thể không bao gồm mạng hoặc phần chờ trước khi nhận. Cả hai đều hữu ích nếu được gọi đúng tên và có nguồn; không dùng số máy chủ để tuyên bố trải nghiệm đầu cuối cùng mức khi chưa đối chiếu.

Nếu có thông báo đã nhận rồi kết quả nghiệp vụ đến sau, cần tách thời gian xác nhận tiếp nhận và thời gian đến kết quả. Phản hồi tiếp nhận nhanh không chứng minh giao dịch đã hoàn tất.

### Phần mềm phản hồi khác người duyệt bắt đầu xem xét

Một chức năng phân cấp trả trong hai giây có thể giúp thao tác thuận lợi, nhưng phiếu vẫn phải chờ người duyệt hàng giờ. Thời gian chờ nghiệp vụ còn phụ thuộc tải, năng lực và cách làm việc. Đặc tả hiệu năng không thay mục tiêu cải tiến hàng chờ nghiệp vụ.

## 2. Thông lượng phải có đơn vị đếm và cửa sổ

```text
Thông lượng hoàn tất = số đối tượng hoàn tất trong cửa sổ / độ dài cửa sổ

Thông lượng đúng/thành công =
  số đối tượng hoàn tất đúng và thành công trong cửa sổ / độ dài cửa sổ
```

Cần phân biệt:

- Tốc độ nhận vào: số đã tiếp nhận, chưa chứng minh đã xử lý xong.
- Hoàn tất gồm lỗi: tốc độ có kết quả cuối, chưa chứng minh kết quả có ích.
- Đúng/thành công: kết quả đạt hành vi nghiệp vụ trong phạm vi, không chỉ mã phản hồi truyền nhận.

Đơn vị có thể là yêu cầu/giây, đơn hàng/phút hoặc giao dịch hoàn độc lập/phút. Không thay giữa lần truyền API và giao dịch nghiệp vụ mà giữ nguyên tên chỉ số.

### Yêu cầu đi qua biên cửa sổ

Trong một cửa sổ 100 giây, một số yêu cầu hoàn tất có thể được nhận từ trước; một số vừa nhận chưa hoàn tất khi hết cửa sổ. Vì vậy, tỷ lệ phản hồi của nhóm hoàn tất và tỷ lệ hoàn tất của nhóm được gửi trong cửa sổ là hai phép đo khác.

Một báo cáo cần nêu cách chọn nhóm: theo thời điểm gửi, tiếp nhận hay hoàn tất. Nếu theo nhóm gửi, cần theo dõi đủ kết quả hoặc báo phần chưa xong. Nếu theo nhóm hoàn tất, báo thêm tồn đọng cùng tuổi việc để không giấu các yêu cầu bị kẹt.

### Kiểm tra cân bằng tồn đọng

Nếu không có hủy, chuyển phạm vi hoặc công việc bị mất:

```text
Tồn cuối = tồn đầu + số tiếp nhận − số hoàn tất
```

Nếu số nhận lớn hơn số hoàn tất, tồn tăng. Một cửa sổ ngắn tăng tồn chưa tự chứng minh hệ thống không thể đáp ứng mọi điều kiện vận hành, nhưng không đủ bằng chứng tuyên bố xử lý bền vững đúng tốc độ nhận đó. Cần xem giai đoạn tải, năng lực, hàng chờ và thời gian quan sát phù hợp.

## 3. Mô tả tải theo cách người dùng và hệ thống thật hoạt động

| Chiều tải | Điều cần xác định |
|---|---|
| Chức năng | Tiếp nhận phiếu, tra cứu, phân cấp, báo cáo hay hoàn tiền? |
| Cơ cấu | Tỷ trọng từng chức năng, ca lỗi, gửi lại, dữ liệu mới/cũ. |
| Cường độ | Tốc độ yêu cầu hoặc số tác vụ trong kỳ, mức bình thường và cao điểm. |
| Đồng thời | Số yêu cầu đang xử lý hoặc người dùng đang thao tác theo quy ước. |
| Phân bố | Đều, tăng dần, tăng đột ngột hoặc theo đợt; lịch tăng/giảm cụ thể. |
| Dữ liệu | Số bản ghi, kích thước chứng từ, lịch sử và phân bố giá trị có liên quan. |
| Điều kiện bên ngoài | Kết nối, độ trễ/lỗi đối tác, giới hạn và khả năng nguồn tham chiếu. |
| Thời gian | Khởi động, tăng tải, giữ tải, giảm tải và quan sát sau khi dừng gửi. |

Không coi mọi người dùng đều thực hiện cùng một hành động liên tục nếu đó không phải tình huống cần kiểm tra. Mô hình gửi yêu cầu có chờ phản hồi rồi mới gửi tiếp có thể tự giảm lượng phát ra khi hệ thống chậm; mô hình phát theo tốc độ độc lập có thể làm tồn tăng. Cần ghi cách tạo tải để diễn giải đúng kết quả.

Một tập nhỏ lặp dữ liệu có thể khác tải thật vì bộ nhớ đệm hoặc đường xử lý khác. Môi trường thử nhỏ hơn vận hành cũng ảnh hưởng suy luận. BA phối hợp nhóm hệ thống xác định điều kiện đủ cho quyết định, ghi giới hạn thay vì tự khẳng định hai môi trường tương đương.

Không chạy tải trên hệ thống đang phục vụ người dùng hoặc dùng giao dịch tiền thật khi chưa có phạm vi, môi trường cùng phân công phù hợp. Lựa chọn môi trường là một phần của kế hoạch kiểm chứng, không phải chi tiết có thể bỏ qua.

## 4. Đọc trung bình, phân vị và tỷ lệ đạt

### Trung bình không thể hiện toàn bộ trải nghiệm

Nếu phần lớn yêu cầu rất nhanh nhưng một nhóm nhỏ rất chậm, trung bình có thể không phản ánh nhóm bị ảnh hưởng. Có thể báo thêm phân vị, tỷ lệ vượt mức, lỗi và yêu cầu chưa hoàn tất.

Phân vị p95 thường được dùng để mô tả một mốc mà khoảng 95% quan sát không lớn hơn theo cách tính đã chọn. Có nhiều quy ước tính phân vị; nhóm phải nêu cách dùng, nhất là với mẫu nhỏ hoặc dữ liệu tổng hợp.

Trong một ví dụ dùng **nearest-rank**, sắp N giá trị tăng dần, p95 là giá trị ở vị trí `ceil(0,95 × N)`. Đây là quy ước tính cho ví dụ, không khẳng định mọi công cụ dùng như vậy.

Ví dụ 20 phản hồi có 19 giá trị bằng một giây, một giá trị 20 giây:

```text
Trung bình = (19 × 1 + 20) / 20 = 1,95 giây
p95 theo nearest-rank = giá trị thứ 19 = 1 giây
Lớn nhất = 20 giây
```

p95 thấp không làm phản hồi 20 giây biến mất. Nếu rủi ro cần giới hạn đuôi dài hơn, phải chọn thêm mức phù hợp, số mẫu cùng kỳ quan sát; không suy p99 đáng tin cho mọi vận hành từ một mẫu 20.

### Tiêu chí kết hợp đúng, thành công và thời gian

Một cách diễn đạt:

```text
Tỷ lệ đáp ứng đúng hạn =
  số yêu cầu có kết quả đúng, thành công và R ≤ mức thời gian
  / tổng yêu cầu thuộc nhóm đo đã định nghĩa
  × 100%
```

Yêu cầu trả lỗi rất nhanh không thuộc tử số. Yêu cầu phân sai cấp trong một giây cũng không đạt. Nếu báo phân vị chỉ trên yêu cầu thành công, cần nói rõ và báo lỗi riêng; nếu gộp lỗi, cần tránh để lỗi nhanh làm đường phản hồi trông tốt hơn.

Không thay điều kiện sau khi thấy kết quả. Nếu nhóm muốn đo chỉ tốc độ phản hồi kỹ thuật bất kể kết quả, có thể tạo chỉ số đó, nhưng nó không thay tiêu chí đúng/thành công có ý nghĩa nghiệp vụ.

### Phần chưa hoàn tất phải được nhìn thấy

Yêu cầu chưa có kết quả không có thời gian phản hồi cuối để chèn vào bảng hoàn tất như bằng 0. Báo số lượng, tuổi yêu cầu, thời hạn chờ theo định nghĩa cùng cách theo dõi đến cuối. Nếu công cụ ngừng chờ nhưng phía xử lý còn tiếp tục, phải phân biệt kết quả bên gọi và trạng thái phía xử lý.

## 5. Viết yêu cầu hiệu năng có thể kiểm chứng

Một mẫu:

```text
Đối tượng/chức năng:
Mục đích nghiệp vụ:
Cách tạo tải và mức tải:
Cơ cấu, dữ liệu, phiên bản và môi trường:
Thời gian các giai đoạn và cửa sổ đánh giá:
Mốc đo phản hồi, đơn vị đếm, cách chọn nhóm:
Mức tỷ lệ đúng/thành công trong giới hạn phản hồi:
Mức thông lượng và tỷ lệ lỗi:
Điều kiện tồn đọng, mất/trùng và chất lượng cần giữ:
Nguồn bằng chứng, người kiểm tra và người xác nhận mức:
Giới hạn suy luận và điều kiện kiểm tra lại:
```

Ví dụ đề xuất hoàn toàn giả lập:

> Trong cửa sổ giữ tải 100 giây của kế hoạch P-01 đã xác nhận môi trường, dữ liệu và cách tạo tải, ít nhất 95% yêu cầu phân cấp hoàn tất trong cửa sổ phải có kết quả đúng, thành công trong không quá hai giây theo mốc đầu cuối. Tỷ lệ lỗi trên nhóm hoàn tất không quá 0,5%; thông lượng đúng/thành công tối thiểu 9,8 yêu cầu/giây. Báo số nhận vào, tồn đầu/cuối và tuổi yêu cầu chưa xong; không kết luận chịu tải bền vững nếu chưa có bằng chứng phù hợp về tồn và thời gian quan sát.

Đây là bộ điều kiện cho bài tập tính, chưa phải yêu cầu sản phẩm đầy đủ. Đặc biệt, lựa chọn nhóm hoàn tất có thể bỏ sót yêu cầu chậm chưa xong nên phải đọc cùng tồn/tuổi và có kế hoạch kiểm tra rộng hơn. Khi làm thật cần thống nhất tiêu chí cho nhóm được gửi/nhận, xử lý quá hạn cùng mức tồn có thể chấp nhận nếu quyết định cần đến chúng.

Các mức 95%, hai giây, 0,5%, 9,8 chỉ minh họa. Mức thực tế phải xuất phát từ nhu cầu, tải, khả năng và đánh đổi có người đúng quyền xác nhận. Đặt số quá chặt có thể tăng chi phí; số quá lỏng có thể không phục vụ công việc.

## 6. Giữ tính đúng nghiệp vụ trong kiểm tra hiệu năng

### Duyệt phiếu

Dữ kiện giả lập, số tiền tính bằng đồng Việt Nam:

1. Trước tiên số tiền phải là **số nguyên dương**.
2. Nếu hợp lệ nhưng phiếu thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không làm tròn phần lẻ, đổi 0 thành số dương hoặc bỏ chứng từ để đạt tốc độ. Phiếu 25 triệu thiếu chứng từ chưa được chọn giám đốc; đúng 20 triệu đủ chứng từ phải đến giám đốc. Phân công không tự chấp thuận khoản chi.

Nếu tải tăng làm quy tắc bị bỏ hoặc dữ liệu ghi thiếu, đó là vấn đề dù thời gian phản hồi vẫn tốt. Kiểm tra tải cần đối chiếu một tập kết quả cùng dữ liệu có thể xác minh, không chỉ đếm mã phản hồi.

Đo chờ nghiệp vụ riêng:

```text
Chờ tại cấp duyệt = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  số phiếu đủ điều kiện được phân lần đầu sai cấp
  / tổng phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ; mỗi phiếu tính lần phân đầu, sửa lại không xóa sai. Mẫu số bằng 0 thì chưa xác định tỷ lệ; phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng. Phiếu chưa bắt đầu xem xét cần số lượng/tuổi hàng chờ tại mốc chốt, không gán 0; phiếu đã bắt đầu nhưng thiếu mốc là vấn đề dữ liệu khác.

Mốc quyết định gồm cả xử lý, không thay bắt đầu xem xét. Chuẩn bị/bổ sung nằm ngoài hàng đợi, cần đo riêng nếu đánh giá toàn hành trình. Phần mềm phản hồi nhanh không tự chứng minh chỉ số nghiệp vụ này đã cải thiện.

### Hoàn tiền và thông báo giao hàng: đếm đúng đơn vị

Bối cảnh độc lập: đơn 900.000 đồng có hai yêu cầu hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Nếu hai yêu cầu độc lập thành công một lần và bản gửi lại không tạo khoản hoàn mới, tổng đúng 500.000 đồng, phần giá trị chưa hoàn 400.000 đồng.

Có ba lần gửi không có nghĩa đạt ba giao dịch hoàn độc lập/giây. Có thể báo thông lượng tiếp nhận thông điệp và thông lượng giao dịch nghiệp vụ riêng. Trong tải đồng thời, phải giữ không ghi tiền hai lần, tổng không vượt giới hạn và nguồn kết quả đúng; không khử trùng theo số tiền.

Với API giao hàng, đối soát theo mã vận đơn và mã sự kiện khi trùng, sai thứ tự hoặc thất lạc. Tốc độ nhận cao không chứng minh đủ sự kiện hoặc đúng trạng thái. Giữ thời điểm xảy ra/nhận, nguồn tham chiếu, không đếm bản gửi lại thành sự kiện mới và không tự bịa sự kiện thiếu để đạt số lượng.

Các bối cảnh này không cộng dữ liệu hoặc áp chung ngưỡng duyệt phiếu. Chúng cho thấy phép đo hiệu năng phải giữ ý nghĩa nghiệp vụ của đơn vị đếm.

## 7. Chuẩn bị và đọc bằng chứng kiểm tra

Một báo cáo cần nêu bản giải pháp, cấu hình, môi trường, tập dữ liệu, nguồn ngoài, cách tạo tải, các giai đoạn, cửa sổ cùng cách thu thời gian. Tách khởi động, giữ tải và giai đoạn hoàn tất phần còn lại nếu mục đích so sánh cần như vậy; không trộn các cửa sổ mà không giải thích.

Báo đồng thời:

- Tải được phát ra, được nhận và phần bị từ chối/mất nếu có bằng chứng.
- Hoàn tất, đúng/thành công, lỗi và các nhánh nghiệp vụ theo định nghĩa.
- Phản hồi theo nhóm đo, phân bố, tỷ lệ vượt mức cùng điều kiện lấy mẫu.
- Tồn đầu/cuối, tuổi việc và kết quả theo dõi phần chưa hoàn tất.
- Sai lệch dữ liệu, tiền, trạng thái hoặc quyền quan trọng dưới tải.

Nếu lỗi được sửa hoặc điều kiện thay đổi, kiểm tra lại phần bị ảnh hưởng theo kế hoạch. Không đổi dữ liệu, giảm tải hoặc loại phản hồi chậm rồi gọi là cùng một bài thử đạt. Có thể thử cấu hình khác, nhưng phải nhận diện phiên bản và kết luận theo điều kiện mới.

Một lần đạt trên môi trường thử hỗ trợ chính các điều kiện đó. Khi vận hành cần quan sát tải thật, phân bố dữ liệu, nguồn ngoài và mức sử dụng. Việc thử không thay trách nhiệm theo dõi sau triển khai; dữ liệu sau dùng cũng không tự giải thích mọi nguyên nhân nếu thiếu nguồn đối chiếu.

## 8. Bài thực hành: nhanh nhưng chưa đạt toàn bộ tiêu chí

### Đề bài và dữ liệu giả lập

Một bài kiểm tra phân cấp dùng cùng quy tắc tiền/chứng từ/ngưỡng mục 6. Cấu hình tải, môi trường và cách đo của kế hoạch P-01 đã được xác nhận cho mục đích bài tập. Mọi yêu cầu được tiếp nhận trong bài là yêu cầu nghiệp vụ độc lập, chưa có gửi trùng; mỗi yêu cầu tính một lần. Cửa sổ đánh giá là **100 giây**, có thể chứa hoàn tất của một số yêu cầu đã được nhận trước khi cửa sổ bắt đầu.

Trong cửa sổ:

- Có **20 yêu cầu tồn đầu**.
- Tiếp nhận thêm **1.020 yêu cầu**.
- Hoàn tất **1.000 yêu cầu**; không có hủy, mất hoặc chuyển phạm vi trong dữ liệu được xác nhận.
- Cuối cửa sổ còn **40 yêu cầu chưa hoàn tất**. Không có thời gian phản hồi cuối hoặc tuổi cụ thể của 40 yêu cầu trong đề.

Trong nhóm **1.000 yêu cầu hoàn tất**:

| Nhóm | Số yêu cầu | Kết quả và thời gian đầu cuối |
|---|---:|---|
| A | 900 | Đúng, thành công, không quá một giây. |
| B | 70 | Đúng, thành công, trên một đến không quá hai giây. |
| C | 20 | Đúng, thành công, trên hai đến không quá ba giây. |
| D | 10 | Lỗi kỹ thuật, phản hồi 0,1 giây. |

Các nhóm không trùng nhau. Tất cả mốc của nhóm hoàn tất có cùng định nghĩa và đủ để phân loại khoảng; đề không cho giá trị riêng từng yêu cầu để tính chính xác trung bình hoặc phân vị.

Tiêu chí giả lập đã đặt trước:

1. Ít nhất **95% nhóm hoàn tất** phải có kết quả đúng, thành công trong không quá **hai giây**.
2. Tỷ lệ lỗi kỹ thuật của nhóm hoàn tất không quá **0,5%**.
3. Thông lượng đúng/thành công trong cửa sổ ít nhất **9,8 yêu cầu/giây**.
4. Muốn kết luận đáp ứng tải bền vững phải có bằng chứng về tồn đọng và kỳ quan sát phù hợp; bài không đặt một ngưỡng tồn chấp nhận cụ thể.

Một báo cáo nháp ghi:

> “Có 980 phản hồi trong hai giây nên đạt 98%. Nhận 1.020 yêu cầu tức thông lượng thành công là 10,2/giây. Bốn mươi yêu cầu chưa xong tính bằng 0 giây nên trung bình càng thấp. Vì ba tiêu chí số đều tốt, hệ thống chắc chắn chịu mọi tải và giảm chờ người duyệt.”

Thực hiện:

1. Tính tốc độ tiếp nhận, thông lượng hoàn tất và thông lượng đúng/thành công.
2. Tính tỷ lệ đúng/thành công trong hai giây cùng tỷ lệ lỗi, đối chiếu từng tiêu chí; không dùng một tiêu chí đạt để bù tiêu chí khác không đạt.
3. Kiểm tra cân bằng tồn, nêu mức tăng và giới hạn kết luận bền vững.
4. Chỉ ra lỗi của báo cáo nháp và những đại lượng chưa tính chính xác được từ bảng khoảng.
5. Nêu vì sao 40 yêu cầu chưa xong không thể thêm giá trị 0 hoặc bị bỏ hoàn toàn; đề xuất dữ liệu cần bổ sung.
6. Viết lại một yêu cầu hiệu năng có cấu trúc và đoạn kết luận ngắn giữ đúng phạm vi; phân biệt với kết quả thời gian chờ nghiệp vụ.

Hãy tự tính trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Ba tốc độ khác nhau**

```text
Tiếp nhận = 1.020 / 100 = 10,2 yêu cầu/giây
Hoàn tất, kể cả lỗi = 1.000 / 100 = 10 yêu cầu/giây
Đúng/thành công = (900 + 70 + 20) / 100 = 9,9 yêu cầu/giây
```

Nhận vào 10,2 không chứng minh thành công 10,2. Hoàn tất 10/giây bao gồm mười phản hồi lỗi. Nhóm hoàn tất có thể gồm việc nhận trước cửa sổ, không được coi 1.000 là toàn bộ kết quả cuối của chính 1.020 yêu cầu nhận trong cửa sổ.

**2. Tiêu chí đúng hạn và lỗi**

```text
Đúng, thành công, ≤ hai giây = 900 + 70 = 970
Tỷ lệ đúng hạn = 970 / 1.000 × 100 = 97% → đạt mức ≥ 95%

Lỗi kỹ thuật = 10 / 1.000 × 100 = 1% → không đạt mức ≤ 0,5%

Thông lượng đúng/thành công = 9,9/giây → đạt mức ≥ 9,8/giây
```

980 phản hồi nhanh gồm mười lỗi; chỉ số tốc độ thuần có thể là 98% nhưng không phải tiêu chí đúng/thành công đã đặt. Toàn bộ bộ điều kiện số chưa đạt vì tỷ lệ lỗi vượt mức. Không đổi cách đếm hoặc lấy trung bình kết quả ba tiêu chí để báo chung đạt.

**3. Tồn và khả năng duy trì**

```text
Tồn cuối = 20 + 1.020 − 1.000 = 40
Tăng tồn = 40 − 20 = 20 yêu cầu trong 100 giây
```

Trong cửa sổ này, lượng nhận vượt lượng hoàn tất và tồn tăng. Chưa đủ căn cứ tuyên bố bền vững ở tốc độ tiếp nhận đó hoặc mọi tải. Cần xem giai đoạn giữ tải dài hơn/phù hợp, tuổi yêu cầu, khả năng xử lý sau cửa sổ và điều kiện vận hành. Đề chưa có ngưỡng tồn cho phép nên không tự thêm một tiêu chí để kết luận vi phạm ngưỡng cụ thể; vẫn phải nêu thiếu bằng chứng cho tuyên bố bền vững.

**4. Đại lượng chưa có đủ dữ liệu**

Không tính chính xác trung bình hoặc p95 từ các khoảng rộng; có thể biết giới hạn/nhóm chứa một phân vị theo quy ước, chưa biết giá trị chính xác. Không biết thời gian đến kết quả cuối của 40 yêu cầu, cũng chưa biết tỷ lệ cuối cùng của chính nhóm 1.020 yêu cầu nhận trong cửa sổ.

Chưa có dữ liệu chờ người duyệt, tải người, mốc bắt đầu xem xét hoặc mức nền nghiệp vụ để kết luận giảm chờ. Một bài thử phần mềm không thay số liệu vận hành hoặc chứng minh mọi chức năng, mọi tải đều đạt.

**5. Phần chưa xong và bước tiếp**

Giữ mã, thời điểm gửi/nhận, tình trạng tại mốc chốt và tuổi của 40 yêu cầu; theo dõi đến kết quả cuối theo kế hoạch, phân biệt quá hạn bên gọi với xử lý phía sau còn tiếp tục. Không gán 0 vì chưa có kết quả, không bỏ chúng khỏi đánh giá dòng công việc.

Điều tra lỗi kỹ thuật, đối chiếu tính đúng dưới tải và nguồn sự kiện, giữ bản/môi trường/cấu hình. Kiểm tra lại sau thay đổi có liên quan, tránh tuyên bố đạt từ riêng nhóm hoàn tất nhanh. Nếu có gửi lại ở bài thử tiếp, cần giữ mã để tách lần truyền khỏi giao dịch, không tăng thông lượng nghiệp vụ giả.

**6. Kết luận minh họa**

> Trong cửa sổ 100 giây của P-01, tỷ lệ đúng/thành công trong hai giây là 97% và thông lượng đúng/thành công là 9,9 yêu cầu/giây, đạt hai mức tương ứng. Tỷ lệ lỗi 1% vượt mức 0,5%; tồn tăng từ 20 lên 40 yêu cầu nên chưa đủ bằng chứng về đáp ứng tải bền vững. Cần xử lý lỗi, theo dõi phần chưa hoàn tất và kiểm tra theo kế hoạch trước kết luận rộng hơn. Kết quả này chưa đánh giá thời gian chờ người duyệt.

Yêu cầu hiệu năng dùng lại cấu trúc mục 5, nhưng phải ghi đúng điều kiện cùng nhóm đo được xác nhận. Lượng hóa có ích khi số liệu thể hiện tốc độ của kết quả có ý nghĩa, giữ phần lỗi/chưa xong và dẫn đến quyết định phù hợp, thay vì chỉ chọn một con số nhanh nhất để báo đạt.