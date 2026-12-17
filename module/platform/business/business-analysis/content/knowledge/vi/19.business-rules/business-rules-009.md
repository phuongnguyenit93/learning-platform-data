# Truy từ chính sách đến điểm kiểm soát và bằng chứng tuân thủ

Một quy tắc xuất hiện trong tài liệu chưa chứng minh quy trình đã làm đúng. Một nút bị khóa chưa chứng minh mọi đường xử lý đều bị chặn. Một nhật ký ghi “thành công” cũng chưa giải thích được ai làm gì, với dữ liệu và căn cứ nào.

BA cần nối căn cứ nghiệp vụ với quy tắc cụ thể, nơi kiểm soát được thực hiện và bằng chứng cho từng trường hợp. Bài học hướng dẫn xây chuỗi truy vết đó bằng tình huống duyệt phiếu đề nghị chi. “Tuân thủ” trong bài là đối chiếu với các quy tắc đã nêu, không phải kết luận đáp ứng một văn bản pháp luật hay tiêu chuẩn bên ngoài.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Tách căn cứ chính sách, quy tắc, mục tiêu kiểm soát và cơ chế kiểm soát.
- Xác định điểm kiểm soát trước khi tác động không phù hợp xảy ra.
- Chọn bằng chứng phù hợp với kết luận cần đưa ra.
- Phân biệt thiết kế có kiểm soát với kiểm soát thực sự hoạt động.
- Lập ma trận truy vết theo hai chiều.
- Phân biệt đạt, có sai lệch, chưa đủ bằng chứng và không áp dụng.
- Đọc chỉ số tuân thủ cùng phạm vi và độ bao phủ bằng chứng.

## 2. Chuỗi truy vết cần trả lời những câu hỏi nào?

```text
Căn cứ/chính sách
  -> Quy tắc nghiệp vụ
  -> Mục tiêu kiểm soát
  -> Điểm và cơ chế kiểm soát
  -> Dữ liệu/bằng chứng
  -> Kết luận đối chiếu
  -> Hành động và bằng chứng sau xử lý
```

Sơ đồ trên là quan hệ lập luận, không phải sơ đồ BPMN.

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Căn cứ | Vì sao điều này phải được giữ? | Điều kiện đầu vào và cấp duyệt đã được xác nhận |
| Quy tắc | Điều kiện và kết quả cụ thể là gì? | Đủ điều kiện từ 20 triệu thuộc giám đốc |
| Mục tiêu kiểm soát | Cần ngăn hoặc phát hiện điều gì? | Không phân công sai ngưỡng |
| Điểm kiểm soát | Kiểm tra ở đâu, vào lúc nào? | Trước tạo phân công |
| Cơ chế | Thực hiện bằng cách nào? | Đánh giá ngưỡng trên dữ liệu đủ điều kiện |
| Bằng chứng | Làm sao biết cơ chế đã hoạt động? | Dữ liệu tại phân công, cấp theo quy tắc, cấp đầu thực tế |
| Kết luận | Trường hợp này đáp ứng hay chưa? | Đúng 20 triệu đến trưởng bộ phận là sai lệch |
| Theo dõi | Sửa gì và xác minh lại ra sao? | Kiểm tra cấu hình, giữ lịch sử và chạy ca biên |

Một mục tiêu kiểm soát có thể cần nhiều cơ chế. Một bằng chứng có thể hỗ trợ nhiều câu hỏi. Không cần tạo quan hệ một–một giả tạo, nhưng phải truy được các liên kết.

## 3. Xác định đúng căn cứ trước khi dựng kiểm soát

### 3.1. Dữ kiện bắt buộc

Bài đặt nhãn **CTX-01** cho nhóm dữ kiện được cung cấp:

1. Kiểm tra số tiền trước: phải là số nguyên dương. Số 0, âm và có phần thập phân không hợp lệ; không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Số tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

CTX-01 là mã tham chiếu học tập, không phải tên văn bản chính sách thật. Chưa có toàn văn chính sách, người ký, ngày hiệu lực hoặc chủ sở hữu trong doanh nghiệp. Không tự tạo các thông tin đó.

Có thể diễn đạt mục đích quản lý của ví dụ là giữ điều kiện đầu vào và đúng thẩm quyền. Đây là cách tóm tắt để hiểu chuỗi, không bổ sung một chính sách mới.

### 3.2. Giới hạn quan trọng

- Chọn cấp chưa phải chấp thuận khoản chi.
- Bài chưa có danh mục chứng từ cụ thể.
- Bài chưa có SLA, ủy quyền hoặc chính sách tự duyệt.
- Không được dùng chờ lâu làm căn cứ tự đổi cấp.
- Cần xác nhận cơ chế quản trị nếu triển khai ở một tổ chức thực tế.

Các giả định về người kiểm tra hoặc hệ thống hỗ trợ phải được ghi riêng với quy tắc bắt buộc.

## 4. Từ quy tắc đến mục tiêu và điểm kiểm soát

Bài giả định người đề nghị lập/sửa/bổ sung; kế toán tiếp nhận xác nhận đầu vào và điều phối; hệ thống có thể hỗ trợ kiểm tra, định tuyến và ghi nhận; cấp phù hợp ra quyết định. Sau gửi lại, kiểm tra bản hiện tại từ số tiền trước.

| Mã | Quy tắc hoặc yêu cầu | Mục tiêu kiểm soát | Điểm kiểm soát đề xuất |
|---|---|---|---|
| CP1 | Số tiền nguyên dương, kiểm tra trước | Không cho đầu vào không hợp lệ đi sâu | Khi tiếp nhận dữ liệu, trước kiểm tra chứng từ và chọn cấp |
| CP2 | Đủ chứng từ trước chọn cấp | Không chọn cấp trên phiếu thiếu điều kiện | Ngay trước sự kiện xác định cấp |
| CP3 | Dưới 20 triệu/trên hoặc bằng ngưỡng theo CTX-01 | Lần phân công đầu đúng cấp | Khi đánh giá cấp và trước đưa vào hàng đợi |
| CP4 | Cấp phù hợp thực hiện duyệt | Không để người sai vai trò ra quyết định | Khi nhận thực hiện và khi ghi quyết định |
| CP5 | Đo sai cấp lần đầu | Không làm mất lịch sử sau sửa | Khi tạo phân công đầu và mọi lần thay đổi |
| CP6 | Đo chờ thực tế | Không lẫn phân công, bắt đầu và hoàn tất | Tại các sự kiện vào hàng đợi, bắt đầu và kết thúc |

Cách diễn đạt ngưỡng ở CP3 phải hiểu đúng: giám đốc từ 20 triệu, không chỉ trên 20 triệu. Tên điểm kiểm soát không thay thế phát biểu điều kiện đầy đủ.

CP5–CP6 là cơ chế hỗ trợ yêu cầu đo theo quy ước thực hành sẽ định nghĩa. Không tự suy ra thời hạn lưu nhật ký hoặc nghĩa vụ bên ngoài.

### 4.1. Chọn điểm kiểm soát theo thời điểm tác động

Nếu yêu cầu là bổ sung trước chọn cấp, một kiểm tra sau khi đã chọn chỉ giúp phát hiện muộn. Nó không chứng minh điều kiện trước đó đã được giữ.

Nếu mục tiêu là đúng người quyết định, chỉ kiểm tra cấp được phân công chưa đủ. Cần đối chiếu người thực tế và vai trò tại sự kiện.

Một điểm kiểm soát cần bao phủ các đường thực hiện trong phạm vi. Chỉ chặn nút trên giao diện chưa chứng minh đường API hoặc thao tác khác không tạo tác động.

## 5. Phân biệt phòng ngừa, phát hiện và xử lý sau sai lệch

| Loại | Ví dụ trong bài | Kết luận có thể hỗ trợ |
|---|---|---|
| Phòng ngừa | Không cho chọn cấp khi chứng từ chưa đủ | Chặn sai lệch tại điểm đã thiết kế nếu cơ chế thực sự hoạt động |
| Phát hiện | Đối chiếu cấp đầu với số tiền và điều kiện | Nhận diện sai lệch đã xảy ra |
| Xử lý/khôi phục | Sửa phân công về đúng cấp, giữ lịch sử | Hạn chế hoặc giải quyết một phần hệ quả |

Phát hiện và sửa có giá trị, nhưng không xóa việc lần đầu đã sai. Một báo cáo sau sửa chỉ nhìn cấp mới nhất sẽ không còn đủ để đánh giá CP3 theo lần đầu.

Một bản ghi nhật ký chủ yếu tạo khả năng quan sát. Nó chỉ tham gia ngăn ngừa nếu cơ chế thực hiện thật sự sử dụng kết quả để chặn đường đi. Không gọi mọi hoạt động ghi log là kiểm soát phòng ngừa.

## 6. Chọn bằng chứng theo kết luận cần đưa ra

### 6.1. Ba mức bằng chứng

| Mức | Ví dụ | Giới hạn |
|---|---|---|
| Thiết kế có kiểm soát | Sơ đồ có nhánh thiếu chứng từ, đặc tả có điều kiện | Chưa chứng minh phần đang chạy làm đúng |
| Cấu hình/hiện thực | Biểu thức ngưỡng, cơ chế chặn trong phiên bản xác định | Chưa chứng minh mọi dữ liệu thực tế đi qua đúng đường |
| Hoạt động trên trường hợp | Chuỗi sự kiện, dữ liệu, người và kết quả | Kết luận trong phạm vi mẫu và kỳ quan sát |

Để đánh giá một điều kiện, thường cần kết hợp các mức. Tài liệu nói >= 20 triệu nhưng cấu hình dùng > là chênh lệch. Cấu hình đúng nhưng dữ liệu bị đổi đơn vị cũng có thể tạo kết quả sai.

### 6.2. Bằng chứng phù hợp từng điểm

| Điểm | Bằng chứng cần tìm |
|---|---|
| CP1 | Giá trị đầu vào gốc, kết quả kiểm tra, thời điểm, phiên bản, đường tiếp theo |
| CP2 | Kết quả chứng từ theo lần gửi, thời điểm xác nhận đủ và thời điểm chọn cấp |
| CP3 | Số tiền/điều kiện tại phân công, quy tắc liên quan, cấp cần nhận và cấp đầu thực tế |
| CP4 | Người thực tế, tài khoản, vai trò/thẩm quyền tại quyết định, kết quả gắn phiếu |
| CP5 | Cấp đầu, thời điểm đầu, lần sửa, lý do và liên kết bản trước/sau |
| CP6 | Mốc vào hàng đợi, trạng thái đã bắt đầu và mốc thực tế, mốc hoàn tất nếu có |

Một trạng thái hiện tại “chứng từ đủ” không chứng minh lúc chọn cấp đã đủ. Một tài khoản hiện có vai trò giám đốc không tự chứng minh họ có vai trò đó tại quyết định cũ.

### 6.3. Chất lượng của bằng chứng

Cần xem bằng chứng có:

- Liên quan đúng câu hỏi.
- Đúng mã phiếu và phiên bản.
- Đủ sự kiện cần thiết.
- Có nguồn và thời điểm hiểu được.
- Nhất quán với các nguồn khác.
- Có khả năng phát hiện hoặc giải thích điều chỉnh.

Có một bảng dữ liệu không tự chứng minh mọi bản ghi chính xác hoặc không thể sửa. Cách bảo vệ, phân quyền và giữ lịch sử cần phù hợp yêu cầu được xác nhận.

Nếu so thời gian giữa nhiều nguồn, cần hiểu đơn vị, múi giờ và độ tin cậy thời điểm. Không dùng thứ tự hiển thị tùy ý để kết luận thứ tự nghiệp vụ.

## 7. Lập ma trận truy vết

Có thể dùng bảng gọn:

| Căn cứ | Quy tắc/điểm | Điều phải thấy | Bằng chứng | Trường hợp kiểm chứng |
|---|---|---|---|---|
| CTX-01 về số tiền | CP1 | Đầu vào không nguyên dương chưa đi tiếp | Giá trị gốc, kết quả và chuỗi tiếp theo | 0, âm, thập phân; số nguyên dương |
| CTX-01 về chứng từ | CP2 | Chọn cấp sau khi đủ | Kết quả chứng từ và sự kiện chọn | Đúng 20 triệu nhưng thiếu chứng từ |
| CTX-01 về ngưỡng | CP3 | Dưới ngưỡng trưởng bộ phận, từ ngưỡng giám đốc | Dữ liệu tại phân công và cấp đầu | 19.999.999; 20.000.000; 20.000.001 |
| CTX-01 về cấp duyệt | CP4 | Người thực hiện đúng vai trò tương ứng | Vai trò tại quyết định và kết quả | Phân công đúng nhưng người khác vai trò thực hiện |
| Yêu cầu đo và quy ước bài | CP5 | Sửa không xóa lần đầu | Lịch sử phân công | Sai cấp rồi sửa |
| Yêu cầu đo và quy ước bài | CP6 | Chờ dùng mốc bắt đầu thực tế | Sự kiện và trạng thái | Chưa bắt đầu; đã bắt đầu nhưng thiếu mốc |

Truy xuôi giúp biết một quy tắc đã có kiểm soát và cách kiểm chứng chưa. Truy ngược từ một bản ghi giúp biết nó chứng minh điều kiện nào, trong phạm vi nào.

Một bằng chứng có thể phục vụ CP2 và CP3, nhưng không lấy việc có nhiều liên kết làm bằng chứng mạnh hơn nếu dữ liệu gốc vẫn thiếu.

## 8. Bốn kết luận khi đối chiếu

| Kết luận | Khi dùng |
|---|---|
| Đạt theo bằng chứng | Đủ căn cứ về điều kiện áp dụng và hành vi đáp ứng |
| Có sai lệch | Có bằng chứng hành vi không khớp điều kiện bắt buộc |
| Chưa đủ bằng chứng | Chưa xác định được sự kiện, điều kiện hoặc thứ tự cần thiết |
| Không áp dụng | Điều kiện để kiểm tra không xuất hiện trong trường hợp |

Không thấy bản ghi chưa luôn chứng minh công việc không xảy ra. Nếu cơ chế ghi nhận đã được quy định bắt buộc, thiếu bản ghi là vấn đề của kiểm soát ghi nhận; việc nghiệp vụ có thực hiện hay không vẫn có thể chưa rõ.

Không áp dụng khác thiếu bằng chứng. Phiếu đã phân công nhưng thiếu dữ liệu đầu vào tại lúc đó không được đưa sang “không áp dụng” chỉ để loại khỏi đánh giá.

Một sai lệch quan trọng không được bù bằng nhiều mục đạt khác. Cần báo theo từng điểm, thay vì chỉ tổng điểm chung che điều kiện bị vượt.

## 9. Bộ dữ liệu thực hành

Các phiếu độc lập, thời điểm cùng ngày và tính theo giờ lịch. Những phần không được ghi là thiếu đã có mã phiếu, phiên bản và căn cứ phù hợp trong dữ liệu giả lập.

| Phiếu | Số tiền, đồng | Chuỗi bằng chứng đầu vào và phân công |
|---|---:|---|
| A | 19.000.000 | Số tiền hợp lệ 08:55; chứng từ đủ 08:57; chọn/phân công trưởng bộ phận 09:00 |
| B | 20.000.000 | Số tiền hợp lệ 09:01; chứng từ đủ 09:02; phân công đầu trưởng bộ phận 09:05; sửa giám đốc 09:15 |
| C | 20.000.000 | Số tiền hợp lệ 09:00; chứng từ thiếu 09:01; chọn giám đốc 09:03; bổ sung đủ và kiểm tra lại 09:10; phân công giám đốc 09:12 |
| D | 0 | Kiểm tra không hợp lệ 09:01; trả sửa 09:02; chưa kiểm tra chứng từ, chưa chọn hoặc phân công |
| E | 25.000.000 | Số tiền hợp lệ 09:15; chứng từ đủ 09:16; chọn/phân công giám đốc 09:20 |
| F | 21.000.000 | Số tiền hợp lệ 09:30; phân công giám đốc 09:35; chứng từ hiện tại đủ nhưng thiếu thời điểm và phiên bản đã kiểm tra |

Dữ liệu người thực hiện:

| Phiếu | Bắt đầu thực tế | Vai trò khi quyết định | Hoàn tất quyết định |
|---|---|---|---|
| A | 09:10 | Trưởng bộ phận | 09:20 |
| B | 09:25 | Giám đốc | 09:40 |
| C | 09:30 | Giám đốc | 09:45 |
| D | Chưa có | Chưa có | Chưa có |
| E | 09:40 | Trưởng bộ phận | 09:55 |
| F | Đã bắt đầu, thiếu thời điểm | Giám đốc | 09:55 |

Vai trò tại quyết định đã được xác nhận. Không có ngoại lệ hoặc ủy quyền được cung cấp. Với B, chưa ai xem xét trước 09:25.

F thiếu lịch sử chứng từ, không chỉ thiếu một nhãn trên màn hình. Chưa đủ để xác định thứ tự kiểm tra hoặc tính đủ điều kiện tại phân công. Vai trò người quyết định của F lại có bằng chứng, nên không loại F khỏi mọi câu hỏi một cách máy móc.

## 10. Đọc các trường hợp theo điểm kiểm soát

| Phiếu | CP1 — Số tiền/thứ tự | CP2 — Chứng từ trước chọn | CP3 — Phân công đầu đủ điều kiện, đúng cấp | CP4 — Vai trò quyết định |
|---|---|---|---|---|
| A | Đạt | Đạt | Đạt | Đạt |
| B | Đạt | Đạt | Có sai lệch | Đạt |
| C | Đạt | Có sai lệch | Đạt tại lần phân công | Đạt |
| D | Đạt | Không áp dụng | Không áp dụng | Không áp dụng |
| E | Đạt | Đạt | Đạt | Có sai lệch |
| F | Chưa đủ bằng chứng về thứ tự | Chưa đủ bằng chứng | Chưa đủ bằng chứng về điều kiện lúc phân công | Đạt |

### 10.1. Vì sao B vẫn có sai lệch?

B đúng 20 triệu, đủ chứng từ, nên cấp đầu phải là giám đốc. Việc đã sửa cho thấy cơ chế phát hiện/xử lý có hoạt động trong trường hợp này; không chứng minh cơ chế phòng ngừa ban đầu đã giữ đúng.

Để đánh giá CP5, cần thấy cả lần đầu và lần sửa. Chỉ nhìn cấp cuối sẽ bỏ sai lệch.

### 10.2. Vì sao C có lỗi dù phân công sau bổ sung?

Yêu cầu là bổ sung trước khi chọn cấp. C đã chọn giám đốc lúc 09:03, trước đủ chứng từ 09:10. Việc tạo phân công 09:12 không xóa hành vi chọn sớm.

Một kiểm tra chỉ nhìn thời điểm phân công sẽ bỏ sót CP2. Cần bằng chứng của điểm quyết định thật sự, không chỉ một sự kiện về sau.

### 10.3. Vì sao E phân công đúng vẫn chưa đủ?

Đầu ra chọn cấp và nơi phân công là giám đốc, nhưng người quyết định có vai trò trưởng bộ phận. CP3 đạt không làm CP4 đạt. Cần kiểm soát người thực hiện tại sự kiện.

Không tự tạo giả định ủy quyền để hợp thức hóa trường hợp vì dữ kiện chưa có.

### 10.4. Vì sao F chưa kết luận ở một số điểm?

Hiện tại đủ chứng từ không chứng minh quá khứ. Cần nguồn gắn đúng phiên bản và thời điểm. Tuy nhiên, phần vai trò người quyết định đã đủ bằng chứng nên vẫn đánh giá CP4 được.

F cũng thiếu mốc bắt đầu thực tế. Dùng 09:55 hoàn tất thay thế sẽ không tạo ra một số đo chờ đúng.

## 11. Báo tỷ lệ cùng độ bao phủ bằng chứng

Với một điểm kiểm soát, nên báo số áp dụng, đạt, sai lệch, chưa đủ bằng chứng và không áp dụng.

Quy ước phân tích của bài:

```text
Độ bao phủ kết luận
  = (Số đạt + Số sai lệch)
    / Số trường hợp thuộc phạm vi áp dụng
    × 100%

Tỷ lệ đạt trên nhóm có thể kết luận
  = Số đạt / (Số đạt + Số sai lệch) × 100%
```

Đối với CP2:

- Áp dụng: A, B, C, E, F, tổng 5.
- Đạt: A, B, E, tổng 3.
- Sai lệch: C, tổng 1.
- Chưa đủ bằng chứng: F, tổng 1.
- Không áp dụng trong tập ban đầu: D.

```text
Độ bao phủ CP2 = 4 / 5 × 100% = 80%
Tỷ lệ đạt trên nhóm kết luận được = 3 / 4 × 100% = 75%
```

Không gọi 75% là mức đạt đã chứng minh của toàn bộ năm trường hợp mà không báo phần thiếu. Nếu tính 3/5 = 60%, đó là tỷ lệ phạm vi đã có bằng chứng đạt; không biến 40% còn lại đều thành sai lệch.

Mẫu nhỏ này không tự đại diện toàn bộ doanh nghiệp. Cần nêu nguồn, kỳ và cách chọn trước khi diễn giải mức phổ biến.

## 12. Đối chiếu phép đo với bằng chứng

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

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ tại lúc phân công. Sửa cấp không xóa lỗi đầu. Phiếu chưa đủ điều kiện mà đã phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp này. Mẫu số 0 thì chưa xác định.

Trong mẫu, A, B, C, E có bằng chứng đủ điều kiện tại phân công đầu. B sai:

```text
Tỷ lệ sai cấp trên nhóm xác định đủ điều kiện
  = 1 / 4 × 100% = 25%
```

F cần bổ sung bằng chứng, không tự coi là đủ điều kiện để tăng mẫu số. D chưa phân công.

Chờ tính được trên bốn trường hợp:

| Phiếu | Khoảng chờ |
|---|---:|
| A | 10 phút |
| B | 20 phút |
| C | 18 phút |
| E | 20 phút |

Trung bình là **17 phút**. E có mốc bắt đầu thực tế nên tính được khoảng thời gian; số đo không xác nhận vai trò quyết định là đúng.

F báo thiếu dấu thời gian, không gán bằng 0 hoặc dùng mốc hoàn tất. Với phiếu chưa bắt đầu ở một mốc chốt, cần báo tuổi hàng đợi riêng, chưa có khoảng chờ kết thúc. Thời gian bổ sung trước phân công không gộp vào chờ duyệt.

Tỷ lệ sai cấp không phát hiện hết C hoặc E: một trường hợp chọn sớm, một trường hợp người thực hiện sai. Cần giữ chuỗi kiểm soát thay vì dùng một chỉ số thay mọi kết luận.

## 13. Trách nhiệm với bằng chứng và phát hiện

| Trách nhiệm | Vai trò cần xác định |
|---|---|
| Xác nhận quy tắc và phạm vi | Chủ thể có thẩm quyền nghiệp vụ |
| Chịu trách nhiệm về kiểm soát trong quy trình | Chủ quy trình/vai trò được giao |
| Thực hiện kiểm soát | Con người hoặc thành phần hệ thống theo thiết kế |
| Giữ và cung cấp bằng chứng | Người/nguồn quản lý dữ liệu, vận hành hoặc triển khai được giao |
| Đối chiếu và phân tích | BA/người đánh giá theo phạm vi |
| Quyết định hành động nghiệp vụ | Vai trò có quyền phù hợp |

Người giữ dữ liệu không tự có quyền đổi quy tắc. Người phát hiện không tự được sửa một quyết định nghiệp vụ ngoài thẩm quyền. Vai trò cụ thể phải được tổ chức xác nhận.

Một phát hiện nên ghi căn cứ, phạm vi, bằng chứng, kết luận, phần chưa biết, người xử lý và tiêu chí kiểm chứng lại. Không chỉ ghi “đã báo bên liên quan”.

## 14. Thực hành

Phần này chỉ chứa đề bài. Hãy tự hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Dựng chuỗi truy vết

Chọn CP1, CP2 và CP3.

Với mỗi điểm:

1. Ghi căn cứ trong CTX-01.
2. Viết mục tiêu kiểm soát.
3. Nêu thời điểm cần kiểm soát.
4. Liệt kê bằng chứng cần giữ.
5. Viết một ca thuận lợi và một ca biên/không đạt.
6. Nêu phần chỉ nhìn giao diện chưa đủ chứng minh.

### Bài 2. Phân biệt phát hiện và phòng ngừa

Dùng B, C và E:

1. Nêu sai lệch và điểm kiểm soát liên quan.
2. Chỉ ra kết quả nào về sau không xóa sai lệch ban đầu.
3. Đề xuất loại bằng chứng cần khi kiểm chứng lại sau sửa.
4. Giải thích vì sao một báo cáo cấp cuối không đủ.
5. Giải thích vì sao phân công đúng chưa chứng minh người quyết định đúng.

### Bài 3. Tính và diễn giải CP2

Yêu cầu:

1. Xác định các nhóm đạt, sai, chưa đủ bằng chứng và không áp dụng.
2. Tính độ bao phủ và tỷ lệ đạt trên nhóm có thể kết luận.
3. Nêu cách diễn giải 60%, 75% và 80% đúng phạm vi.
4. Giải thích vì sao không coi F là đạt vì chưa thấy vi phạm.
5. Nêu dữ liệu cần để tiếp tục đánh giá F.

### Bài 4. Kiểm tra bằng chứng của phép đo

Dùng mẫu A–F:

1. Tính sai cấp trên nhóm xác định đủ điều kiện.
2. Tính chờ trung bình đủ mốc.
3. Nêu giới hạn của kết quả.
4. Nếu dùng mốc hoàn tất của F làm bắt đầu, vì sao sai?
5. Nêu có đủ căn cứ kết luận đạt hoặc vi phạm SLA không?

## 15. Tự đối chiếu

### Đối chiếu Bài 1

CP1 xuất phát từ số tiền nguyên dương và kiểm tra trước. Cần chặn trước chứng từ/chọn cấp. Bằng chứng gồm đầu vào gốc, kết quả kiểm tra và sự kiện tiếp theo. Ca 0, âm và thập phân phải không qua; số nguyên dương được kiểm tra tiếp theo điều kiện.

CP2 xuất phát từ bổ sung trước chọn cấp. Bằng chứng gồm phiên bản, kết quả chứng từ và thời điểm chọn. Ca 20 triệu đủ chứng từ có thể chọn giám đốc; cùng số tiền thiếu chứng từ chưa chọn cấp.

CP3 xuất phát từ ngưỡng dưới 20 triệu và từ 20 triệu trên phiếu đủ điều kiện. Cần giữ cấp đầu và đầu vào tại đó. Ca 19.999.999 thuộc trưởng bộ phận; đúng 20 triệu thuộc giám đốc.

Giao diện có thể thể hiện đúng nhưng phần thực thi vẫn tạo công việc hoặc lưu cấp sớm. Cần bằng chứng mức thực thi khi kết luận về hành vi đó.

### Đối chiếu Bài 2

B sai CP3 ở lần đầu. Sửa về giám đốc là xử lý sau phát hiện, không xóa sai lệch. Cần kiểm chứng điều kiện ngưỡng và lịch sử lần đầu/sửa.

C sai CP2 vì chọn lúc 09:03 trước đủ 09:10. Phân công sau bổ sung không làm quá khứ đúng. Cần kiểm chứng sự kiện chọn thật sự, không chỉ nhìn phân công.

E sai CP4 vì người quyết định có vai trò trưởng bộ phận dù phân công giám đốc. Cần bằng chứng người/vai trò tại quyết định và cơ chế thực hiện.

Báo cáo cấp cuối bỏ mất lần đầu của B. Phân công đúng chỉ cho thấy nơi nhận dự kiến/thực tế ở bước đó, chưa chứng minh ai ra quyết định.

### Đối chiếu Bài 3

CP2 có 3 đạt, 1 sai lệch, 1 chưa đủ bằng chứng trong 5 áp dụng; D không áp dụng.

- 60% = 3/5: phạm vi có bằng chứng đạt.
- 75% = 3/4: tỷ lệ đạt trên nhóm kết luận được.
- 80% = 4/5: độ bao phủ kết luận.

Không có bằng chứng vi phạm không đồng nghĩa bằng chứng đáp ứng. Với F, cần kết quả chứng từ đúng phiên bản và thời điểm, nối với chọn/phân công. Nếu không tìm được, giữ giới hạn thay vì tự dựng một sự kiện quá khứ.

### Đối chiếu Bài 4

Nhóm đủ điều kiện có bằng chứng tại phân công là A, B, C, E; B sai, nên tỷ lệ **25%**. F chưa đủ để xác định điều kiện tại lúc đó, D chưa phân công. Cần báo phần chưa biết cùng kết quả, không giấu bằng cách loại âm thầm.

Chờ A, B, C, E là 10, 20, 18, 20 phút, trung bình **17 phút** trên bốn ca. E vẫn có sai vai trò, số đo không làm hành vi hợp lệ.

Dùng mốc hoàn tất F thay bắt đầu sẽ tính cả công đoạn xem xét vào chờ và che dữ liệu thiếu. F phải được báo riêng.

Chưa có SLA, lịch tính hoặc phạm vi cam kết thời gian được cung cấp. Không kết luận đạt hoặc vi phạm chỉ từ các số phút.

## 16. Khép phát hiện bằng bằng chứng mới

Một phát hiện chỉ được xem là đã xử lý trong phạm vi khi tiêu chí đích có bằng chứng đáp ứng. Với B cần ca biên đúng ngưỡng; với C cần chứng từ đủ trước chọn; với E cần đúng người/vai trò thực hiện. Việc đã có người nhận sửa hoặc đã triển khai một thay đổi chưa đủ để khép.

Giữ nguồn, phiên bản và quan hệ trước/sau để việc đánh giá có thể được tái hiện. Nếu thay quy tắc trong tương lai, cần xác nhận phạm vi và hiệu lực; không dùng bản mới để làm các sự kiện cũ trông đúng.

Chuỗi từ căn cứ đến kiểm soát và bằng chứng giúp người đọc thấy rõ điều phải giữ, nơi phải giữ và cách biết nó đã được giữ. Nó cũng làm phần chưa biết hiện ra, để quyết định cải tiến dựa trên căn cứ thay vì chỉ dựa vào tuyên bố tuân thủ.
