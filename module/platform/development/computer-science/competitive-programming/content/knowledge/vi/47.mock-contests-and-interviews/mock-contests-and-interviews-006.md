# Lập lịch giải lại sau một tuần và so tỷ lệ tự giải theo chủ đề với thời gian tới lần nộp đúng

Giải được một bài ngay sau khi đọc lời giải chưa cho biết bạn có thể tự dựng lại thuật toán khi thi. Một lượt giải lại sau bảy ngày giúp kiểm tra khả năng nhớ lại, tái tạo lập luận và cài đặt trong giới hạn thời gian, bộ nhớ. Tuy nhiên, giải lại đề đã biết và giải một đề mới là hai phép đo khác nhau.

Mục tiêu của bài này là tạo một lịch ôn có thể thực hiện được, đo kết quả nhất quán và quyết định tuần tiếp theo nên luyện gì. Không dùng một lần AC nhanh hơn để kết luận rằng cả chủ đề đã vững.

## 1. Chốt đơn vị đo trước khi đặt lịch

Trong bài học này, một **lượt thử** là một bài đã được mở và có thời gian thực sự dành cho việc giải trong một buổi. Nộp lại năm lần vẫn là một lượt thử, không phải năm mẫu.

Một bài được ghi nhận **tự giải có AC** khi đồng thời thỏa mãn:

- Người học tự xây dựng lập luận và mã nguồn, không mở mã cũ, lời giải, gợi ý thuật toán, trợ lý sinh lời giải hoặc nhận chỉ dẫn quyết định từ người khác trong lượt thử.
- Có lần nộp được hệ thống chấm chấp nhận, ký hiệu AC, trước hạn của buổi.
- Nhật ký đủ để xác định lần AC đầu tiên và thời gian thực sự dành cho bài đó.

Đọc lại đề và dùng phản hồi thông thường của hệ thống chấm, như WA hoặc TLE, là một phần của quá trình thi nếu quy định buổi luyện cho phép. Đọc lời giải để sửa sau WA là có trợ giúp. Nếu đã tự AC rồi mới đọc lời giải sau khi chốt buổi, lần tự AC trước đó vẫn giữ nguyên.

**Đã từng xem lời giải ở buổi trước** không làm lượt giải lại tự động trở thành “có trợ giúp trong buổi”. Nhưng lượt đó phải mang nhãn **đề đã biết**, không được báo cáo là giải đề mới. Đây là sự phân biệt giữa hai trục:

| Trục | Các giá trị cần phân biệt |
|---|---|
| Mức độ quen đề trước buổi | Chưa biết đề; đã thử nhưng chưa giải; đã giải hoặc đã xem lời giải |
| Trợ giúp trong lượt thử | Không; có, kèm thời điểm và loại trợ giúp |

Nếu chạy ngoại tuyến, ghi “chưa chấm”, cùng kết quả tự kiểm tra. Không đổi thành AC chỉ vì qua hết mẫu hoặc qua bộ sinh của mình. Có thể báo riêng số bài tự hoàn thành và tự kiểm tra, nhưng không nhập chúng vào tỷ lệ tự giải có AC từ hệ thống chấm.

## 2. Lập lịch D+7 từ ngay sau buổi thi

Gọi ngày thi ban đầu là D0. Đặt một phiên giải lại vào D0 cộng bảy ngày, tốt nhất giữ một khung giờ đủ yên tĩnh và đủ 90 phút. Lịch cần có đầu ra cụ thể, không chỉ ghi “ôn lập trình”.

Một mục lịch phù hợp là:

> D+7: thi lại 90 phút, viết từ tệp trống, không mở mã hoặc ghi chú lời giải. Sau khi hết giờ, dành một khoảng riêng để chốt nhật ký và phân loại lỗi. Đầu ra: mã nguồn, nhật ký lượt thử, bảng theo chủ đề và một việc sửa yếu điểm cho tuần tới.

Quy trình chuẩn bị:

1. **Ngay sau D0:** lưu mã, lịch sử nộp và các khoảng chuyển bài. Chốt điểm trong 90 phút trước khi học tiếp.
2. **Sau khi chốt điểm:** tự giải tiếp bài bỏ dở trước khi xem gợi ý; ghi phản ví dụ cho cách làm sai. Nếu xem lời giải, ghi rõ. Đây là học bổ sung, không phải điểm thi bổ sung.
3. **Trước D+7:** kiểm tra có đủ đề, môi trường biên dịch và tệp ghi nhật ký. Cất mã cũ và ghi chú lời giải khỏi vùng làm việc.
4. **Tại D+7:** bắt đầu từ các tệp trống. Giữ đồng hồ 90 phút chạy liên tục, tự phân bổ thời gian và ghi mọi lần chuyển bài.
5. **Sau D+7:** chốt số liệu trước, rồi mới mở mã cũ để tìm nguyên nhân khác biệt.

Nếu phải dời buổi sang D+9, ghi đúng khoảng cách chín ngày, không đổi nhãn thành “sau một tuần”. Nếu giải lại sớm trong tuần vì cần học, ghi thêm lần tiếp xúc đó; kết quả D+7 khi ấy không còn là kiểm tra sau bảy ngày không gặp lại bài.

### Giữ nguyên đề hay thay đề?

Trong tình huống thi thử ban đầu, ba đề phải là đề chưa đọc lời giải. Nếu đã biết một bài trước D0, nhờ bạn học chọn bài chưa xem có độ khó tương đương và ghi mã thay thế trước khi bấm giờ.

Ở D+7, mục đích là **giải lại chính những bài của D0**, nên giữ nguyên mã bài đã thực sự thi, kể cả mã thay thế. Không thay bằng đề khác rồi gọi đó là đo khả năng giải lại. Một buổi đề mới có thể kiểm tra khả năng vận dụng, nhưng phải có nhãn và bảng kết quả riêng.

## 3. Ghi nhật ký đủ để trừ thời gian chuyển bài

Nhật ký nộp bài theo tình huống thực hành dùng các cột:

```csv
problem,opened_min,idea_min,submitted_min,verdict,first_error,next_action
```

Các mốc phút đều tính từ lúc bắt đầu buổi thi, không khởi động lại đồng hồ khi đổi bài. Với một bài, giữ cùng mốc mở đầu ở các dòng nộp lại. Mốc ý tưởng là lúc có phương án đầu tiên đủ rõ để kiểm tra và triển khai, không phải lúc đã chắc chắn phương án đúng.

Chỉ các cột này chưa đủ để trừ thời gian đi làm bài khác. Hãy ghi thêm nhật ký khoảng làm việc:

```csv
session,problem,start_min,end_min,stop_reason
D7,A,0,18,AC
D7,B,18,43,chua_chung_minh_duoc_chuyen_trang_thai
D7,C,43,65,AC
D7,B,65,90,het_gio
```

Mỗi khoảng có dạng nửa mở `[start_min, end_min)`. Độ dài là hiệu hai mốc. Không để hai bài chiếm cùng một khoảng thời gian; ghi riêng thời gian nghỉ hoặc sự cố nếu có.

Bảng tổng hợp cho mỗi lượt thử nên có thêm:

| Trường | Ý nghĩa |
|---|---|
| `session`, `problem` | Buổi và mã bài thực tế, đủ để nối với lịch sử nộp |
| `topic` | Chủ đề chính, gắn sau buổi để không gợi ý thuật toán trước thi |
| `prior_exposure` | Tình trạng quen đề trước buổi |
| `assistance` | Có trợ giúp trong buổi hay không, thời điểm nếu có |
| `active_min` | Tổng phút thực sự làm bài trước AC đầu tiên hoặc trước lúc dừng |
| `first_ac_min` | Mốc AC đầu tiên trên đồng hồ chung; để trống nếu chưa có |
| `judge_state` | AC, chưa có AC, hoặc chưa chấm |
| `error_class` | Hiểu đề, ý tưởng, chứng minh, cài đặt, kiểm thử, độ phức tạp |
| `next_action` | Một việc cụ thể để sửa nguyên nhân |

Một bài có thể có nhiều kỹ thuật. Để bảng tổng không đếm trùng, chọn một nhãn chính nhất quán. Nếu phân tích nhiều nhãn, nói rõ các nhóm giao nhau và không cộng số lượt của chúng thành tổng số bài.

## 4. Tính hai thước đo riêng, không ép thành một điểm

### 4.1. Tỷ lệ tự giải theo chủ đề

Với chủ đề `c` trong một nhóm bài đã xác định:

- `N_c`: số lượt thử thuộc chủ đề đó.
- `S_c`: số lượt thử tự giải có AC trong hạn.
- `R_c = S_c / N_c`.

Luôn hiển thị phân số bên cạnh phần trăm. “1/1, 100%” ít bằng chứng hơn nhiều so với “8/10, 80%”. Khi `N_c = 0`, báo “chưa thử”, không ghi 0% hay 100%.

Bài có thử nhưng chưa nộp, chưa AC, hoặc cần trợ giúp để hoàn thành vẫn nằm trong mẫu số. Không loại nó chỉ vì kết quả không đẹp. Với bài ngoại tuyến, ghi thêm số “chưa chấm” để người đọc hiểu vì sao tỷ lệ AC chưa phản ánh đầy đủ khả năng tự hoàn thành.

Báo cả **độ bao phủ**, tức số bài đã thử trên số bài dự kiến. Chỉ mở một bài dễ trong ba bài có thể tạo tỷ lệ tự giải 1/1 nhưng không đồng nghĩa giải được toàn bộ bộ đề. Điểm thi trong tình huống thực hành vẫn là số bài AC trong 90 phút trên ba bài, không thay mẫu số ba bằng số bài đã mở.

So D0 với D+7 bằng hai hàng hoặc hai cột riêng. Không gộp các lần thử cùng bài thành những mẫu độc lập để làm tỷ lệ trông đáng tin hơn.

### 4.2. Thời gian tới lần nộp đúng đầu tiên

Với bài tự AC trong hạn, thời gian làm việc tới lần AC đầu tiên là tổng phần thời gian dành cho bài đó trước AC:

```text
T_AC = tổng độ dài các khoảng đang làm bài, cắt tại mốc AC đầu tiên
```

Ví dụ, làm B từ phút 18 đến 43 rồi từ phút 65 đến 90 thì đã dành 50 phút cho B. Khoảng từ lúc mở B đến lúc dừng là 72 phút, nhưng có 22 phút làm C ở giữa. Không ghi 72 phút là thời gian thực sự giải B.

Giữ cả hai thông tin vì chúng trả lời hai câu hỏi khác nhau:

- **Mốc AC trên đồng hồ chung:** bài có kịp hạn thi hay không?
- **Thời gian thực sự làm bài:** đã tốn bao nhiêu công sức cho bài đó?

Đồng hồ chung không dừng khi chuyển bài, nghỉ hay gặp lỗi môi trường. Phút AC thứ 93 vẫn ở ngoài lượt thi 90 phút, dù thời gian thực sự làm bài ít hơn 90 phút.

Nếu chưa AC, viết “chưa có AC sau 50 phút làm việc”. Không đặt `T_AC = 50`, không đặt bằng 0 và không bỏ hàng đó khỏi bảng. Đó là quan sát chưa hoàn tất, không phải một lần nộp đúng chậm.

Khi có nhiều bài cùng chủ đề, có thể báo trung vị `T_AC` của các bài tự AC, kèm đúng số bài tạo nên trung vị đó và tỷ lệ tự giải của cả nhóm. Một trung vị thấp chỉ vì các bài khó đều thất bại không phải tiến bộ về tốc độ.

### 4.3. Tách nút thắt ý tưởng và triển khai

Từ mốc ý tưởng đầu tiên, có thể tách thời gian làm việc thành:

- Từ mở đề đến ý tưởng đầu tiên.
- Từ ý tưởng đầu tiên đến AC đầu tiên.

Cả hai phần đều phải trừ thời gian làm bài khác. Phần sau có thể gồm cả sửa ý tưởng sai, không chỉ gõ mã. Nếu ý tưởng ban đầu bị phản ví dụ bác bỏ, ghi thêm sự kiện đó thay vì dời mốc ý tưởng về sau cho số liệu đẹp hơn.

Điều này giúp chọn việc học: thiếu phương án phù hợp với ràng buộc khác với có phương án đúng nhưng sai chỉ số hoặc tràn số.

## 5. Bài tập đọc kết quả từ lượt thi 90 phút

Dùng đúng bộ bài của tình huống “Thi thử 90 phút và phỏng vấn truy vấn”:

| Bài | Mã | Nhãn phân tích sau buổi |
|---|---|---|
| A | CSES 1094 | Quét dãy, tham lam |
| B | CSES 1634 | Quy hoạch động |
| C | CSES 1667 | Đồ thị, BFS |

Đây là nhãn phục vụ thống kê sau buổi, không phải lời giải để mở trước khi thi. Nếu D0 đã dùng mã thay thế, nhật ký thật phải dùng mã thay thế ấy.

**Dữ liệu dưới đây là ví dụ giả lập để luyện cách tính, không phải lịch sử nộp đã được xác minh.** Ký hiệu AC trong ví dụ biểu diễn một lần chấp nhận giả định từ hệ thống chấm. Cả hai buổi đều không dùng trợ giúp trong 90 phút.

| Buổi | Bài | Các khoảng làm việc | Kết quả trong hạn |
|---|---|---|---|
| D0 | A | [0, 24) | AC tại phút 24 |
| D0 | B | [24, 53) | Chưa AC khi chuyển bài |
| D0 | C | [53, 90) | Hết giờ, chưa AC |
| D+7 | A | [0, 18) | AC tại phút 18 |
| D+7 | B | [18, 43), [65, 90) | Hết giờ, chưa AC |
| D+7 | C | [43, 65) | AC tại phút 65 |

Sau D0, người học xem lời giải B trong buổi chữa bài. Vì vậy, tại D+7, B là đề đã biết và đã từng xem lời giải, dù không có trợ giúp trong chính lượt giải lại.

Hãy tự tính trước khi đọc phần đối chiếu:

1. Điểm thi D0 và D+7 là bao nhiêu?
2. Mỗi chủ đề có tỷ lệ tự giải như thế nào ở hai buổi?
3. Thời gian thực sự làm B ở D+7 là bao nhiêu? Có được đưa nó vào trung vị thời gian tới AC không?
4. Có thể nói A nhanh hơn bao nhiêu phần trăm? Có thể tính mức giảm thời gian tới AC cho C không?
5. Kết quả này đã chứng minh người học giải được đề BFS mới hay chưa?

### Tự đối chiếu

| Chủ đề chính | D0: tự AC / đã thử | D+7: tự AC / đã thử | Thời gian tới AC tự giải |
|---|---:|---:|---|
| Quét dãy, tham lam | 1/1, 100% | 1/1, 100% | A: 24 → 18 phút |
| Quy hoạch động | 0/1, 0% | 0/1, 0% | Chưa có AC ở cả hai buổi |
| Đồ thị, BFS | 0/1, 0% | 1/1, 100% | C: chưa có ở D0; 22 phút ở D+7 |

- Điểm thi tăng từ **1/3 lên 2/3**. Độ bao phủ đều là 3/3.
- B ở D+7 dùng `(43 - 18) + (90 - 65) = 50` phút. Không đưa 50 vào tập thời gian tới AC; báo riêng “chưa AC sau 50 phút”.
- A giảm 6 phút, tương đương `6 / 24 = 25%` thời gian so với lần đầu. Đây là cải thiện trên cùng đề đã gặp.
- C đã chuyển từ chưa hoàn thành sang hoàn thành. Không có thời gian AC ở D0 để tính phần trăm giảm.
- Mỗi chủ đề mới có một bài. Cũng chưa có đề mới để đo khả năng vận dụng. Không kết luận “đã vững BFS” từ việc giải lại C.

Tổng thời gian làm việc của mỗi buổi đều là 90 phút. Chuyển bài chỉ phân phối lại thời gian, không tạo thêm thời gian. Các lời giải hoặc lần nộp sau hạn được lưu để học, không bổ sung vào hai điểm số trên.

## 6. Dùng bảng đo để quyết định việc luyện tiếp theo

Đọc kết quả theo thứ tự: khả năng tự hoàn thành, nguồn lỗi, rồi mới đến tốc độ.

| Quan sát | Diễn giải có thể dùng | Hành động cụ thể |
|---|---|---|
| Cùng đề tự AC ở cả hai buổi và nhanh hơn | Khả năng tái tạo trên đề đó tốt hơn | Giữ lịch ôn thưa hơn; kiểm tra thêm bằng một đề mới cùng kỹ thuật |
| Giải lại AC nhưng đề mới cùng nhóm vẫn cần gợi ý | Nhớ đề tốt hơn khả năng nhận ra cấu trúc | Luyện nhận diện trạng thái, bất biến hoặc mô hình trước khi xem lời giải |
| Chưa AC, phần lớn thời gian trước ý tưởng | Có thể thiếu mô hình hoặc lập luận | Viết lại ràng buộc, phương án chậm và điều kiện để cải tiến |
| Có ý tưởng sớm nhưng liên tục WA | Có thể yếu cài đặt hoặc kiểm thử | Rút gọn phản ví dụ, chỉ ra bất biến bị vi phạm và thêm kiểm thử hồi quy |
| TLE hoặc MLE dù qua mẫu | Chưa khớp giới hạn thời gian hoặc bộ nhớ | Tính lại độ phức tạp và lượng dữ liệu lưu; so hai phương án trên cùng đầu vào |
| Nhanh hơn nhưng ít bài tự AC hơn | Không đủ căn cứ nói tiến bộ | Xem bài thất bại và mức khó; không tối ưu một con số thời gian riêng lẻ |

Những diễn giải này là giả thuyết để kiểm tra bằng nhật ký, không phải chẩn đoán chắc chắn. Chẳng hạn, B có thêm thời gian ở D+7 nhưng vẫn chưa AC không tự nó chứng minh thuật toán kém: cần xem người học đang vướng ở mô hình, chứng minh, mã hay kiểm thử.

Một quyết định tốt phải chuyển thành công việc kiểm tra được. Thay “ôn DP nhiều hơn” bằng:

> Trước lần thử tiếp theo, tự viết ý nghĩa trạng thái, điều kiện khởi tạo và thứ tự tính của B; tạo một ca nhỏ bác bỏ cách làm sai đã ghi. Sau đó đóng ghi chú và giải lại từ tệp trống. Lượt có mở ghi chú vẫn được đánh dấu có trợ giúp.

Nếu muốn đo khả năng giải **đề mới**, chọn bộ mới trước buổi, chốt mã và giới hạn, rồi ghi riêng. So những nhóm có mức khó và điều kiện gần nhau; không lẫn thời gian AC của đề cũ quen thuộc với đề mới để tạo một số trung bình chung.

## 7. Mẫu báo cáo ngắn có thể dùng hằng tuần

```text
Ngày D0:
Ngày giải lại thực tế:
Khoảng cách giữa hai buổi:
Nhóm: giải lại đề đã biết / đề mới
Giới hạn buổi: 90 phút
Các lần tiếp xúc bổ sung trước buổi:
Điều kiện khác D0: ngôn ngữ, máy, giới hạn, gián đoạn

Điểm AC trong hạn: ... / 3
Độ bao phủ: đã thử ... / 3
Theo chủ đề:
- Chủ đề: tự AC / đã thử; T_AC của bài tự AC; bài chưa AC và phút đã làm
- Trợ giúp trong buổi: ...
- Số bài chưa chấm ngoại tuyến: ...

So với D0:
- Điều đã cải thiện có bằng chứng:
- Điều chưa thể kết luận:
- Lỗi ưu tiên sửa:
- Việc luyện tiếp theo và tiêu chí hoàn thành:
```

Lưu kèm nhật ký, mã nguồn và lịch sử nộp để kiểm tra nguồn số liệu. Với bộ nộp của tình huống thực hành, giữ cả bộ sinh, phản ví dụ đã rút gọn và bảng đo hai phương án trên cùng đầu vào; ghi rõ kết quả nào là tự kiểm tra, kết quả nào đến từ hệ thống chấm.

Trước khi chốt báo cáo, kiểm tra bốn điều: không tính AC ngoài hạn, không bỏ bài thất bại khỏi mẫu số, không coi bài chưa AC có thời gian AC, và không gọi giải lại đề cũ là giải đề mới. Một lịch ôn tốt tạo được bằng chứng cho quyết định học tiếp, không chỉ tạo thêm một hàng 100%.

