# Tách quy tắc thường thay đổi khỏi luồng quy trình ổn định

Một quy trình có thể giữ các bước “nhận phiếu, kiểm tra, phân công, xem xét, ghi kết quả” trong thời gian dài, còn điều kiện phân loại hoặc cách xác định nơi nhận có thể được điều chỉnh. Nếu các điều kiện được chép rải rác vào nhiều sơ đồ, màn hình và cấu hình, mỗi lần thay đổi dễ tạo ra những bản áp dụng khác nhau.

BA cần xác định phần nào nên được quản lý như quy tắc hoặc quyết định riêng, phần nào vẫn là luồng tổ chức công việc và hợp đồng giữa hai phần là gì. Bài học sử dụng duyệt phiếu đề nghị chi để minh họa. Ngưỡng đang áp dụng trong mọi ví dụ vẫn là 20.000.000 đồng; bài không tự đề xuất thay ngưỡng.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt điều kiện quyết định với thứ tự và trách nhiệm trong quy trình.
- Nhận diện quy tắc có dấu hiệu biến động hoặc được dùng lại.
- Tách một quyết định khỏi luồng mà không bỏ điều kiện tiên quyết.
- Viết hợp đồng đầu vào, đầu ra và phiên bản của quyết định.
- Giữ truy vết khi đánh giá lại hoặc sửa phân công.
- Phân biệt thay đổi tham số, logic và cấu trúc quy trình.
- Kiểm chứng sự nhất quán giữa quy tắc, nơi gọi và nơi sử dụng kết quả.

## 2. Tách để quản lý thay đổi, không phải tách mọi thứ

Một cách nhìn:

| Phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Luồng quy trình | Ai làm gì, theo thứ tự nào, chờ và kết thúc ở đâu? | Nhận → kiểm tra → phân công → xem xét |
| Quy tắc | Điều kiện hoặc ràng buộc nào phải đúng? | Chỉ chọn cấp khi đủ điều kiện |
| Quyết định | Với dữ liệu này, kết quả cần dùng là gì? | Cấp phải nhận phiếu là giám đốc |
| Hợp đồng liên kết | Khi nào được đánh giá, dùng dữ liệu nào và kết quả có nghĩa gì? | Chỉ gọi chọn cấp sau xác nhận số tiền và chứng từ |

Tách quy tắc không có nghĩa đưa nội dung cho một đối tác bên ngoài, cũng không bắt buộc tạo một hệ thống độc lập. Có thể là bảng quy tắc được quản lý riêng, cấu hình có kiểm soát hoặc một thành phần đánh giá quyết định, tùy phạm vi.

Không phải quy tắc nào cũng cần một dịch vụ riêng. Nếu logic đơn giản, chỉ dùng ở một nơi và ổn định, việc tách quá nhiều có thể làm tăng công sức liên kết và vận hành. Cần dựa trên lịch sử thay đổi, số nơi sử dụng và rủi ro không nhất quán.

## 3. Căn cứ bắt buộc trong tình huống

1. Kiểm tra số tiền trước: phải là số nguyên dương. Số 0, âm và có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Phân công không đồng nghĩa chấp thuận khoản chi. Không có dữ kiện về SLA, ủy quyền, tự duyệt hoặc danh mục chứng từ cụ thể.

Bài giả định người đề nghị sửa/bổ sung, kế toán xác nhận điều kiện đầu vào, hệ thống có thể hỗ trợ chọn/phân công và cấp phù hợp xem xét. Sau gửi lại, kiểm tra dữ liệu hiện tại từ số tiền trước. Phạm vi chưa gồm thanh toán.

Ngưỡng có thể là ví dụ về một tham số được quản lý, nhưng dữ kiện chưa chứng minh nó thực tế thay đổi thường xuyên. Muốn kết luận mức biến động, cần lịch sử và nguồn xác nhận. Không gọi một quy tắc “hay đổi” chỉ vì nó có con số.

## 4. Nhận diện phần có thể tách

| Dấu hiệu | Vì sao đáng xem xét | Câu hỏi cần thêm |
|---|---|---|
| Cùng điều kiện xuất hiện ở nhiều nơi | Có nguy cơ cập nhật lệch | Có cùng nghĩa và phạm vi thật không? |
| Nội dung được điều chỉnh nhiều lần | Luồng có thể phải sửa chỉ vì một điều kiện | Thay đổi có nguồn, tần suất và hiệu lực nào? |
| Nhiều quy tắc kết hợp thành một câu trả lời | Cần quản lý logic độc lập với màn hình | Đầu vào/đầu ra có rõ không? |
| Cần giải thích kết quả theo phiên bản | Khó truy nếu logic rải rác | Có giữ dữ liệu và bản áp dụng không? |
| Nghiệp vụ cần đọc và xác nhận logic | Mã hoặc sơ đồ quá chi tiết khó đối chiếu | Hình thức biểu đạt nào phù hợp? |

Trong ví dụ duyệt chi, **xác định cấp** là một quyết định có đầu vào và đầu ra rõ. Có thể quản lý bảng ngưỡng riêng với phần tổ chức công việc.

Điều kiện kiểm tra số tiền và chứng từ cũng là quy tắc cần quản lý nhất quán, nhưng chúng đồng thời tạo các ràng buộc trước khi được chọn cấp. Không bỏ chúng khỏi luồng chỉ vì đã có một bảng quyết định ở nơi khác.

### 4.1. Dùng lại phải đúng phạm vi

Không tự dùng quyết định chọn cấp phiếu chi cho hoàn tiền hoặc nghiệp vụ khác chỉ vì cũng có số tiền. Cần đối tượng, thẩm quyền và điều kiện riêng.

Một quy tắc có thể được nhiều kênh gọi nếu chúng thực hiện cùng nghiệp vụ và cùng phạm vi. Nếu có ngoại lệ kênh, phải có căn cứ; không tự cho một đường API bỏ qua chứng từ vì giao diện đã kiểm tra.

## 5. So sánh trước và sau khi tách

### 5.1. Khi điều kiện rải trong luồng

Một thiết kế có thể ghi trực tiếp:

- Sơ đồ dùng “số tiền >= 20 triệu”.
- Một màn hình dùng “số tiền > 20 triệu”.
- Một hướng dẫn thủ công chỉ ghi “phiếu lớn”.
- Một báo cáo suy cấp từ số tiền hiện tại.

Mỗi nơi đang diễn giải một phần logic. Chênh lệch có thể xuất hiện tại đúng ngưỡng hoặc khi dữ liệu thay đổi.

Đây là tình huống giả lập để phân tích, không phải khẳng định các tài liệu thực tế đã có những lỗi đó.

### 5.2. Sau khi có một điểm đánh giá rõ

Luồng khái niệm:

```text
Nhận phiếu
  -> Kiểm tra số tiền
     -> Không hợp lệ: trả sửa
     -> Hợp lệ: kiểm tra chứng từ
        -> Thiếu: trả bổ sung
        -> Đủ: đánh giá "Cấp duyệt của phiếu?"
           -> Kết quả TRUONG_BO_PHAN: phân công trưởng bộ phận
           -> Kết quả GIAM_DOC: phân công giám đốc
        -> Cấp phù hợp xem xét và quyết định
        -> Ghi nhận kết quả
```

Sơ đồ chữ chỉ minh họa logic, không phải bản vẽ BPMN hoặc DMN đầy đủ.

Luồng vẫn cần rẽ nhánh theo kết quả cấp để đưa việc đến đúng nơi. Tách logic không có nghĩa xóa mọi gateway hoặc chỉ còn một task “xử lý tất cả”.

Nếu dùng BPMN, một business rule task có thể biểu diễn bước đánh giá khi giải pháp được thiết kế như vậy. Chỉ đặt ký hiệu chưa tự tạo kết nối đến bộ quy tắc. Một thành phần quy tắc nội bộ cũng không tự trở thành participant/pool riêng.

## 6. Bảng quyết định chọn cấp có phạm vi hẹp

Bảng sau chỉ được đánh giá sau khi phiếu đã đủ điều kiện:

| Điều kiện trước đánh giá | Số tiền đã xác thực | Cấp theo quy tắc |
|---|---:|---|
| Đủ điều kiện | < 20.000.000 đồng | Trưởng bộ phận |
| Đủ điều kiện | >= 20.000.000 đồng | Giám đốc |

Đây là bảng quy tắc nghiệp vụ, chưa phải một mô hình DMN hoàn chỉnh.

Hai nhánh không giao nhau và bao phủ số tiền hợp lệ trong phạm vi. Bằng đúng 20 triệu thuộc giám đốc.

Không thêm dòng “mọi trường hợp còn lại → giám đốc” để xử lý đầu vào thiếu. Phiếu chưa đủ điều kiện phải được xử lý trước, không nhận một cấp mặc định.

### 6.1. Chỉ gọi khi sẵn sàng

Luồng đúng chưa gọi quyết định chọn cấp khi:

- Số tiền chưa được xác nhận hợp lệ.
- Chứng từ thiếu.
- Chứng từ chưa có kết quả xác nhận.
- Dữ liệu không liên kết rõ với lần gửi đang xử lý.

Hợp đồng của thành phần đánh giá cũng nên từ chối đầu vào không đáp ứng điều kiện, để không phát ra cấp sai. Lớp bảo vệ đó không phải lý do gọi sớm rồi tính trước kết quả.

### 6.2. Tách tính cấp khỏi tác động phân công

Một lựa chọn thiết kế hữu ích là bước đánh giá trả về **vai trò**, còn bước phân công tạo công việc và ghi thời điểm. Nhờ đó có thể kiểm tra riêng:

- Quy tắc suy ra cấp đúng không?
- Nơi sử dụng có chuyển đúng kết quả thành phân công không?

Đây là cách tổ chức thiết kế, chưa bắt buộc phải có hai dịch vụ vật lý. Việc ghi bằng chứng đánh giá cũng không đồng nghĩa đã phân công hoặc phê duyệt.

## 7. Viết hợp đồng quyết định

### 7.1. Đầu vào

| Thông tin | Ý nghĩa |
|---|---|
| Mã phiếu | Gắn với đúng đơn vị nghiệp vụ |
| Phiên bản/lần gửi | Xác định dữ liệu dùng để đánh giá |
| Số tiền đã xác thực, VND | Số nguyên dương dùng cho ngưỡng |
| Kết quả kiểm tra số tiền | Căn cứ điều kiện đầu vào |
| Kết quả chứng từ | Đã xác nhận đủ, không phải chỉ chưa thấy thiếu |
| Tham chiếu bằng chứng đầu vào | Có thể truy lại kết quả của đúng phiên bản |

Tên trường và kiểu kỹ thuật cần được xác nhận trong đặc tả. Không tự đổi đơn vị hoặc làm tròn để thỏa hợp đồng.

### 7.2. Đầu ra

| Thông tin | Ý nghĩa |
|---|---|
| Cấp theo quy tắc | TRUONG_BO_PHAN hoặc GIAM_DOC trong phạm vi hiện tại |
| Định danh lần đánh giá | Liên kết đầu vào, kết quả và việc sử dụng |
| Gói/phiên bản quy tắc | Biết nội dung nào tạo kết quả |
| Quy tắc đã áp dụng | Giải thích nhánh được chọn nếu cần |
| Thời điểm đánh giá | Tái hiện chuỗi sự kiện |

Không dùng đầu ra “đạt” nếu phía gọi cần biết vai trò cụ thể. Không dùng đầu ra “đã duyệt” cho kết quả chọn cấp.

Ví dụ dữ liệu giả lập:

```json
{
  "ma_phieu": "PC-20",
  "lan_gui": 2,
  "so_tien_vnd": 20000000,
  "ket_qua_so_tien": "HOP_LE",
  "ket_qua_chung_tu": "DU"
}
```

Đầu ra minh họa:

```json
{
  "ma_danh_gia": "DEC-PC20-2",
  "cap_theo_quy_tac": "GIAM_DOC",
  "goi_quy_tac": "APPROVER-TIER",
  "phien_ban_quy_tac": "v1",
  "can_cu": ["BR-TIER-02"]
}
```

Các mã là quy ước học tập. v1 trong ví dụ vẫn dùng ngưỡng 20 triệu đã cho, không chỉ một văn bản chính sách thật.

### 7.3. Kết quả chưa xác định

Nếu không tạo được kết quả hợp lệ, phía gọi cần biết phải làm rõ hoặc xử lý lỗi theo thiết kế. Không tự chuyển về trưởng bộ phận, giám đốc hoặc tự chấp thuận.

Cần phân biệt:

- Đầu vào chưa đủ điều kiện.
- Không truy cập được thành phần đánh giá.
- Phiên bản không đúng phạm vi.
- Kết quả không thuộc tập vai trò phía gọi hiểu.
- Dữ liệu/căn cứ mâu thuẫn.

Mỗi loại cần hành động và đầu mối được thống nhất. Một thông báo kỹ thuật chung không nên che tất cả.

## 8. Quản lý một nguồn nội dung nhưng nhiều điểm kiểm tra

Tách logic có thể giảm việc diễn giải rải rác, nhưng không có nghĩa chỉ được kiểm tra đầu vào ở đúng một nơi. Giao diện có thể hỗ trợ người dùng phát hiện sớm, còn cơ chế thực hiện vẫn cần bảo đảm điều kiện khi tạo tác động.

Điều cần giữ là cùng nghĩa và phạm vi:

- Số nguyên dương không bị một nơi hiểu là số không âm.
- Đủ chứng từ không bị một nơi hiểu là có ít nhất một tệp.
- Từ 20 triệu không bị một nơi viết thành trên 20 triệu.
- Chưa biết không bị một nơi đổi thành mặc định đạt.

Nếu có nhiều bản hiện thực, cần nguồn được quản lý và cách kiểm chứng nhất quán. Chỉ gọi một thành phần chung chưa tự bảo đảm dữ liệu đúng hoặc nơi sử dụng làm đúng.

BA nên truy được từ quy tắc đến những luồng gọi và báo cáo đối chiếu. Khi thay đổi, biết những nơi cần kiểm tra lại.

## 9. Phân loại thay đổi để biết luồng có còn ổn định không

| Loại thay đổi giả định | Phần có thể bị ảnh hưởng | Câu hỏi cần xét |
|---|---|---|
| Thay giá trị ngưỡng sau khi được xác nhận | Nội dung quy tắc, ca biên, báo cáo | Đầu vào/đầu ra và các bước có giữ nguyên không? |
| Thay điều kiện đủ hồ sơ | Dữ liệu, tiêu chí kiểm tra, hướng dẫn bổ sung | Có thêm bước chuyên môn hoặc dữ liệu mới không? |
| Thêm một vai trò nhận mới | Tập đầu ra, phân công, quyền và luồng | Phía gọi có hiểu kết quả mới không? |
| Yêu cầu hai cấp xem xét theo trình tự | Cấu trúc công việc, chờ và kết thúc | Không còn là một lựa chọn cấp đơn giản |
| Đổi cách thu thập dữ liệu | Hợp đồng đầu vào, điểm xác nhận | Có giữ cùng ý nghĩa và phiên bản không? |

Đây là các tình huống giả định để phân tích tác động, chưa thay đổi quy tắc của bài.

Không hứa rằng mọi thay đổi nghiệp vụ chỉ cần sửa một tham số. Nếu thay cấu trúc quyết định hoặc số hoạt động bắt buộc, luồng có thể phải sửa.

“Tương đối ổn định” là đánh giá có phạm vi, không có nghĩa quy trình sẽ không bao giờ đổi.

## 10. Phiên bản và hiệu lực cần được thiết kế

Một hồ sơ gói quy tắc nên ghi:

- Nội dung và nguồn xác nhận.
- Phiên bản.
- Phạm vi áp dụng.
- Thời điểm hiệu lực nếu đã được xác nhận.
- Sự kiện dùng để chọn phiên bản.
- Các nơi gọi và hợp đồng tương ứng.
- Người/vai trò quản lý.
- Ca kiểm chứng và bằng chứng thay đổi.

Bài chưa có chính sách chọn phiên bản theo ngày gửi, ngày phân công hay ngày đánh giá. Nếu thực tế thay quy tắc, cần xác nhận điểm đó; không tự chọn “luôn dùng bản mới nhất”.

### 10.1. Giữ lịch sử của từng lần đánh giá

Một kết quả nên liên kết với dữ liệu và phiên bản đã dùng. Nếu gửi lại làm số tiền đổi, đánh giá lại sau khi đủ điều kiện, nhưng vẫn giữ các lần trước nếu chúng đã tạo sự kiện cần truy vết.

Sửa phân công không xóa cấp đầu. Phát lại dữ liệu cũ để kiểm tra phải tách khỏi việc tạo công việc thật, tránh một hoạt động đối chiếu làm phát sinh phân công mới.

### 10.2. Không dùng bản mới để làm quá khứ trông đúng

Nếu tương lai có quy tắc được xác nhận khác, một lần phân công cũ cần được đối chiếu theo dữ liệu và căn cứ đúng thời điểm của nó. Không đổi nhãn phiên bản hoặc kết quả cũ chỉ để báo cáo không còn sai lệch.

Đồng thời, nếu một phiên bản có lỗi hiện thực so với căn cứ khi đó, cần giữ và phân tích lỗi, không gọi nó là hợp lệ chỉ vì đã mang mã phiên bản.

## 11. Xử lý gián đoạn và phạm vi chuyển đổi

Tách thành phần có thể tạo thêm phụ thuộc vận hành. Cần làm rõ:

| Tình huống | Nội dung thiết kế cần có |
|---|---|
| Không truy cập được nơi đánh giá | Trạng thái chờ/làm rõ và cách xử lý tạm thời được xác nhận |
| Phía gọi dùng phiên bản/hợp đồng cũ | Phạm vi tương thích và cách phát hiện |
| Đã có kết quả nhưng chưa biết phân công đã tạo chưa | Tra cứu theo định danh, không tạo lại tùy ý |
| Kết quả trả về không thuộc tập hiểu được | Không tự chọn mặc định; chuyển xử lý có căn cứ |
| Bằng chứng đánh giá không được ghi đầy đủ | Báo thiếu, xác minh nguồn và cơ chế ghi thay thế nếu được thống nhất |

Một phương án tạm thời có thể là con người áp dụng căn cứ đang có thẩm quyền và giữ bằng chứng, nếu vai trò và cách làm được xác nhận. Không vì thành phần lỗi mà bỏ chứng từ hoặc cho cấp khác quyết định.

Quay về một phiên bản trước cũng phải xét hiệu lực và phạm vi. “Bản cũ chạy được” chưa chứng minh đúng với căn cứ hiện đang áp dụng.

Tốc độ tính toán của thành phần quy tắc không bằng thời gian chờ duyệt. Giảm vài thao tác chọn cấp chưa tự giải quyết lịch nguồn lực hoặc tồn đọng ở người xem xét.

## 12. Kiểm chứng phần quy tắc và phần liên kết

| Nhóm kiểm chứng | Ví dụ |
|---|---|
| Điều kiện đầu vào | 0, âm, thập phân không được chọn cấp; không làm tròn |
| Ngưỡng | 19.999.999 đủ điều kiện → trưởng bộ phận; đúng 20 triệu → giám đốc |
| Thứ tự | 20 triệu thiếu chứng từ chưa gọi/không phát ra cấp |
| Phiên bản dữ liệu | Bản gửi lại dùng số tiền và kết quả chứng từ hiện tại |
| Hợp đồng | Đầu ra là vai trò, không phải quyết định chấp thuận |
| Nơi sử dụng | Kết quả giám đốc thật sự dẫn đến phân công giám đốc |
| Lịch sử | Sửa không xóa lần đầu, có thể nối kết quả với bản đã dùng |
| Trường hợp chưa rõ | Không có kết quả hợp lệ thì không tự chuyển mặc định |

Hai ví dụ chẩn đoán độc lập:

- Đầu vào đủ điều kiện đúng 20 triệu, thành phần trả trưởng bộ phận: kiểm tra nội dung/phiên bản quy tắc và dữ liệu thực nhận.
- Thành phần trả giám đốc, nhưng công việc tạo cho trưởng bộ phận: kiểm tra nơi sử dụng, ánh xạ và cơ chế phân công.

Không quy cả hai thành “bộ quy tắc sai”. Bằng chứng đầu vào, đầu ra và phân công giúp định vị đúng điểm.

Một prototype có thể mô phỏng hợp đồng, nhưng cần bằng chứng thực thi để kết luận cơ chế đang chạy làm đúng. Không lấy một kết quả dựng sẵn thay cho kiểm tra liên kết.

## 13. Đo kết quả sau thay đổi

Quy ước thực hành:

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ tại lúc liên quan. Sửa cấp không xóa lỗi đầu. Phiếu chưa đủ điều kiện đã phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp. Mẫu số 0 thì chưa xác định.

Phiếu chưa bắt đầu báo tuổi hàng đợi tại chốt, không gán chờ bằng 0. Đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu. Hoàn tất quyết định không thay bắt đầu. Thời gian bổ sung ngoài hàng đợi cần đo riêng.

Ví dụ mẫu đo độc lập:

- 5 phiếu đủ điều kiện đã phân công, 1 sai lần đầu rồi sửa → sai cấp 20%.
- 3 phiếu có chờ 10, 20, 30 phút → trung bình 20 phút trên đúng 3.
- 1 phiếu chưa bắt đầu, tuổi hàng đợi 40 phút → báo riêng.
- 1 phiếu đã bắt đầu nhưng thiếu mốc → báo thiếu dữ liệu.

Cần liên kết kết quả với phiên bản và nguồn phân công để phân tích. Không kết luận tách quy tắc đã loại bỏ sai cấp chỉ vì thành phần tính toán dùng bảng đúng.

## 14. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi xem phần tự đối chiếu.

### Bài 1. Chọn ranh giới tách

Dùng tình huống duyệt chi:

1. Liệt kê phần luồng tổ chức công việc.
2. Chọn một quyết định có thể quản lý riêng.
3. Nêu điều kiện được gọi.
4. Viết bảng đầu vào và đầu ra tối thiểu.
5. Giải thích vì sao không đưa quyết định chấp thuận khoản chi vào bảng ngưỡng đã cho.
6. Nêu dữ liệu cần trước khi kết luận một quy tắc thực tế thay đổi thường xuyên.

### Bài 2. Đánh giá cách thiết kế

Đánh giá:

- A: Tính sẵn cấp từ số tiền lúc nhận, sau đó kiểm tra chứng từ.
- B: Chỉ gọi chọn cấp sau khi đủ điều kiện, đầu ra là vai trò.
- C: Mọi lỗi của thành phần đều mặc định về giám đốc.
- D: Phía gọi dùng kết quả để phân công, ghi riêng kết quả đánh giá và lịch sử.
- E: Đưa ngưỡng vào một bảng nên từ nay không cần sửa luồng trong bất kỳ thay đổi nào.
- F: Chỉ sửa điều kiện ở một màn hình, không xác định nơi khác đang dùng.

### Bài 3. Phân tích thay đổi giả định

Không đổi quy tắc hiện tại của bài. Với từng tình huống tương lai nếu được xác nhận:

1. Chỉ đổi giá trị ngưỡng, vẫn hai cấp cũ.
2. Thêm một vai trò đầu ra mới.
3. Chuyển từ một cấp theo lựa chọn sang hai cấp tuần tự.
4. Thay tiêu chí chứng từ cần thu thập thêm dữ liệu.

Nêu phần có thể cần sửa: nội dung quy tắc, hợp đồng, dữ liệu, luồng, quyền, kiểm chứng và báo cáo.

### Bài 4. Chẩn đoán qua dấu vết

Các trường hợp độc lập:

| Ca | Dữ liệu và kết quả quan sát |
|---|---|
| X1 | Đủ điều kiện, 20 triệu; đầu vào thành phần đúng; trả trưởng bộ phận |
| X2 | Đủ điều kiện, 20 triệu; thành phần trả giám đốc; công việc tạo cho trưởng bộ phận |
| X3 | 20 triệu thiếu chứng từ; đã có kết quả giám đốc trước bổ sung |
| X4 | Phiếu gửi lại có số tiền 20 triệu và đủ chứng từ; nơi gọi dùng kết quả từ bản cũ dưới ngưỡng |
| X5 | Phân công đầu sai, sửa đúng và ghi đè toàn bộ lần đầu |

Yêu cầu:

1. Nêu lớp cần kiểm tra và bằng chứng.
2. Đề xuất tiêu chí khép.
3. Nêu vì sao không quy tất cả về một lỗi ngưỡng.
4. Giải thích ảnh hưởng X5 đến tỷ lệ sai cấp.

## 15. Tự đối chiếu

### Đối chiếu Bài 1

Luồng gồm nhận, kiểm tra, trả sửa/bổ sung, phân công, chờ, xem xét và ghi kết quả. Quyết định có thể tách là “Cấp duyệt của phiếu?” sau khi số tiền hợp lệ và chứng từ đủ.

Đầu vào có mã phiếu, phiên bản, số tiền VND đã xác thực và căn cứ đủ điều kiện. Đầu ra là vai trò cùng thông tin liên kết quy tắc/phiên bản. Không trả “đã chấp thuận”.

Ngưỡng chỉ xác định cấp có trách nhiệm. Chưa có tiêu chí nội dung để quyết định khoản chi được đồng ý. Lịch sử thay đổi, số nơi dùng và yêu cầu quản trị giúp đánh giá mức biến động; không suy từ việc có một con số.

### Đối chiếu Bài 2

A trái thứ tự bổ sung trước chọn cấp.

B phù hợp với ranh giới được đề xuất, nhưng vẫn cần hiện thực và bằng chứng.

C tự tạo nơi nhận mặc định không có căn cứ; cần phân loại lỗi và xử lý chưa rõ.

D hỗ trợ phân tách kết quả logic với tác động công việc và truy vết.

E không đúng. Thay vai trò, số bước hoặc điều kiện dữ liệu có thể làm hợp đồng và luồng đổi.

F để lại nguy cơ nhiều bản diễn giải lệch; cần xác định phạm vi dùng và kiểm chứng các nơi liên quan.

### Đối chiếu Bài 3

Thay giá trị ngưỡng có thể giữ cấu trúc luồng nếu đầu vào, đầu ra và số bước vẫn như cũ, nhưng cần cập nhật nội dung, hiệu lực, ca biên và đối chiếu báo cáo.

Thêm vai trò có thể đổi tập đầu ra, ánh xạ phân công, quyền và nhánh xử lý. Phía gọi cũ có thể chưa hiểu kết quả.

Hai cấp tuần tự đổi cấu trúc công việc và điều kiện kết thúc, không chỉ một tham số.

Thay tiêu chí chứng từ có thể cần thêm dữ liệu, bước xác nhận, hướng dẫn, quy tắc và kiểm chứng. Không chỉ sửa một bảng cấp duyệt.

Mọi thay đổi đều cần nguồn xác nhận và phạm vi hiệu lực. Bài hiện vẫn giữ ngưỡng 20 triệu và một cấp theo điều kiện đã cho.

### Đối chiếu Bài 4

X1 cần kiểm tra nội dung, phiên bản và logic thực nhận của thành phần; ca đúng 20 triệu phải trả giám đốc khi đủ điều kiện.

X2 cần kiểm tra nơi sử dụng/ánh xạ đầu ra thành công việc; đầu ra đúng chưa bảo đảm phân công đúng.

X3 cần kiểm tra điều kiện gọi và mọi nơi phát ra kết quả. Giấu trường trên giao diện không đủ nếu cấp vẫn được chọn trước.

X4 cần kiểm tra phiên bản đầu vào, liên kết kết quả và cơ chế đánh giá lại sau gửi lại. Chỉ dùng kết quả cũ có thể làm sai dù bảng ngưỡng đúng.

X5 cần giữ lịch sử trước/sau và nguồn cho phép tái hiện lần đầu. Ghi đè có thể làm báo cáo dùng cấp cuối rồi cho sai cấp bằng 0, che lỗi đã xảy ra.

Các ca nằm ở các điểm khác nhau của chuỗi: nội dung, hợp đồng sử dụng, điều kiện gọi, phiên bản dữ liệu và lịch sử. Tiêu chí khép phải kiểm tra đúng điểm và các điều kiện liên quan.

## 16. Giữ luồng và quy tắc nhất quán sau khi tách

Một thiết kế tách tốt giúp thay nội dung có phạm vi rõ, truy được nơi dùng và giải thích được kết quả. Nó vẫn giữ các điều kiện trước, dữ liệu đúng phiên bản, thẩm quyền và đường xử lý chưa rõ.

Hồ sơ BA nên chứa luồng ổn định tương đối, danh mục quyết định, hợp đồng, nguồn/phiên bản, các nơi dùng và ca kiểm chứng. Khi có thay đổi, đánh giá tác động thay vì mặc định “chỉ sửa bảng là xong”.

Giá trị của việc tách được chứng minh qua khả năng áp dụng nhất quán, kiểm chứng và quản lý thay đổi. Số lượng thành phần hoặc số gateway giảm chưa đủ để kết luận quy trình đã tốt hơn.
