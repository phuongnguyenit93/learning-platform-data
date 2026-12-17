# Đọc kết quả theo từng lần nộp rồi tách thời gian tìm ý tưởng khỏi thời gian sửa lỗi

Trong một lượt thi thử, “đúng hai bài” cho biết kết quả cuối cùng nhưng chưa cho biết nên luyện gì tiếp. Một người có thể nghĩ ra thuật toán nhanh rồi mất nhiều thời gian sửa chỉ số. Người khác có thể cài đặt đúng ngay sau khi tìm được ý tưởng, nhưng dành phần lớn lượt thi cho một hướng không phù hợp với ràng buộc. Hai trường hợp cần hai cách luyện khác nhau.

Bài học này thuộc chương **Thi thử và phỏng vấn** của nội dung luyện lập trình cạnh tranh. Mục tiêu là biến nhật ký nộp bài thành bằng chứng để phân biệt thời gian đọc và tìm hướng giải, thời gian cài đặt, thời gian sửa lỗi, thời gian đổi thuật toán và thời gian không thực sự làm bài.

## 1. Kết quả cần thu được sau khi phân tích

Sau một lượt thi, với mỗi bài, hãy trả lời được:

1. Ý tưởng đầu tiên xuất hiện khi nào và cụ thể đến mức nào?
2. Mỗi lần nộp thay đổi điều gì so với lần trước?
3. Kết quả chấm chỉ ra điều gì, còn điều gì chưa biết?
4. Bao nhiêu phút thực làm dành cho tìm ý tưởng và bao nhiêu phút dành cho phần việc sau ý tưởng?
5. Nếu phần sau ý tưởng kéo dài, nguyên nhân chính là cài đặt, kiểm thử, sửa lỗi hay phải thay mô hình?
6. Buổi luyện tiếp theo sẽ kiểm chứng một thay đổi nào?

Không dùng một con số tổng hợp để thay cho sáu câu hỏi này. Đặc biệt, **thời gian từ ý tưởng đầu tiên đến lần nộp đúng không mặc nhiên là thời gian sửa lỗi**.

## 2. Quy ước trước khi bấm giờ

### 2.1. Bối cảnh thực hành

Dùng tình huống **thi-thu-90-phut**: dành riêng ba đề chưa đọc lời giải, ký hiệu A, B, C, tương ứng CSES 1094, CSES 1634 và CSES 1667. Nếu đã giải một bài, nhờ người cùng học thay bằng một đề chưa xem có độ khó tương đương và ghi mã thay thế trước khi bắt đầu. Bài học này không cung cấp lời giải của ba đề đó.

Bắt đầu tính giờ khi mở đề đầu tiên. Tổng thời gian là **90 phút**. Mỗi bài có lần nộp được chấp nhận trong thời gian thi được tính một điểm, không phải mỗi lần nộp một điểm. Lượt làm ngoại tuyến ghi riêng là **“chưa chấm”**. Không cộng kết quả làm sau thời hạn vào điểm thi.

Thời gian trong nhật ký dùng phút tính từ lúc bắt đầu, không dùng giờ đồng hồ như 14:35. Có thể dùng số thập phân nếu công cụ ghi được chính xác; không cần giả vờ có độ chính xác đến giây khi chỉ nhớ theo phút.

### 2.2. Khi nào được ghi là “có ý tưởng”?

Ghi mốc ý tưởng đầu tiên khi đã mô tả được một **phương án có thể bắt đầu cài đặt**:

- Dữ liệu hoặc trạng thái nào được lưu?
- Xử lý một bước, một phần tử hoặc một truy vấn như thế nào?
- Vì sao dự kiến phương án cho kết quả đúng?
- Thời gian và bộ nhớ dự kiến có phù hợp với giới hạn không?

“Có vẻ dùng quy hoạch động” chưa đủ. “Trạng thái là ..., chuyển bằng ..., cơ sở là ..., dự kiến ...” đủ cụ thể để ghi nhận, dù sau đó có thể bị phản ví dụ bác bỏ.

Đây là **ý tưởng ứng viên**, không phải chứng nhận đúng. Lưu mốc đầu tiên và nội dung của nó; nếu đổi hướng, ghi thêm `idea_2`, `idea_3`. Không dời mốc đầu tiên về sát lần nộp AC để làm cho thời gian cài đặt có vẻ ngắn hơn.

Nên lưu thêm mức chắc chắn: đã có lập luận đúng, mới có trực giác, hay chưa kiểm tra một trường hợp. Nếu bài kết thúc mà vẫn chưa có phương án cụ thể, để trống mốc ý tưởng, không ghi bằng 0.

### 2.3. Phân biệt ba loại mốc

| Mốc | Ý nghĩa |
|---|---|
| Mở bài | Lần đầu đọc đề trong lượt thi |
| Nộp bài | Gửi một phiên bản mã nguồn |
| Nhận kết quả | Hệ thống trả kết quả cho phiên bản đó |

Khi tính “thời gian đến lần nộp đúng”, dùng thời điểm **nộp của phiên bản sau đó được xác nhận AC**. Khi cần đo độ trễ của hệ thống, lưu riêng thời điểm nhận kết quả. Không trộn thời gian chờ chấm vào tốc độ cài đặt.

Nếu đến phút 90 kết quả vẫn đang chờ, ghi đúng trạng thái chờ và thời điểm nộp, không tự ghi AC. Khi chốt điểm, đối chiếu quy tắc của lượt thi và kết quả xác nhận; một lần nộp sau phút 90 không trở thành điểm trong lượt thi chỉ vì cuối cùng được AC.

## 3. Nhật ký đủ ngắn để dùng trong lúc thi

Dùng đúng hàng tiêu đề của tình huống thực hành:

```csv
problem,opened_min,idea_min,submitted_min,verdict,first_error,next_action
```

Mỗi lần nộp thêm **một dòng mới**. Không sửa đè dòng WA thành AC khi lần nộp tiếp theo thành công.

| Trường | Cách ghi |
|---|---|
| `problem` | A, B, C hoặc mã thay thế đã chốt |
| `opened_min` | Mốc mở bài đầu tiên; lặp lại trên các lần nộp của bài đó |
| `idea_min` | Mốc ý tưởng đầu tiên; các ý tưởng mới ghi ở nhật ký sự kiện |
| `submitted_min` | Mốc gửi phiên bản mã của dòng này |
| `verdict` | Kết quả nhận được; ngoại tuyến ghi “chưa chấm” |
| `first_error` | Sai khác đầu tiên đã quan sát ở lần này, hoặc “chưa rõ”; chưa biết thì không bịa nguyên nhân |
| `next_action` | Một việc cụ thể sẽ làm tiếp theo |

Nếu nội dung một ô chứa dấu phẩy, đặt cả ô trong dấu ngoặc kép theo cú pháp CSV. Có thể ghi tên tệp phiên bản hoặc mã lần nộp trong sổ kèm theo để truy lại đúng mã nguồn.

### Nhật ký chuyển bài là bắt buộc để tính thời gian thực làm

Chỉ bảng các lần nộp không đủ: nó không cho biết giữa hai lần nộp bạn đang làm bài nào. Bổ sung một bảng sự kiện ngắn:

```text
phút | sự kiện | lý do hoặc bằng chứng
39   | rời B sang C | chưa rút được ca sai; đổi bài để bảo vệ thời gian
60   | quay lại B | C đã có AC
65   | B: idea_2 | bỏ giả định đã bị ca nhỏ bác bỏ
```

Ghi cả lúc nghỉ hoặc chờ mà không làm việc gì. Với bài chưa nộp, lưu thời điểm dừng, phần đã làm và vướng mắc. Không tạo ra một lần nộp giả chỉ để có dòng trong CSV.

Một ghi chú tốt mất vài giây: “WA; chưa biết nguyên nhân; thử n=1 và in trạng thái sau mỗi bước”. Một đoạn văn dài kể cảm xúc trong lúc thi thường không giúp ra quyết định.

## 4. Đọc kết quả theo từng phiên bản, không theo cảm giác

Tên và chi tiết kết quả có thể khác giữa các hệ thống. Các nhóm dưới đây dùng để quyết định bước kiểm tra tiếp theo, không thay cho việc đọc thông báo thực tế.

| Kết quả | Điều có thể kết luận | Điều chưa thể kết luận | Bước kiểm tra hữu ích |
|---|---|---|---|
| CE, lỗi biên dịch | Phiên bản chưa biên dịch được ở môi trường chấm | Thuật toán đúng hay sai | Đọc lỗi đầu tiên; kiểm tra cú pháp, kiểu dữ liệu, chuẩn ngôn ngữ |
| WA, sai đáp án | Có ít nhất một kiểm tra không thỏa yêu cầu đầu ra | Lỗi chắc chắn nằm ở chỉ số hay ở thuật toán | Tìm ca nhỏ; đối chiếu với lời giải vét cạn đáng tin |
| TLE, quá thời gian | Phiên bản không hoàn tất trong giới hạn theo điều kiện chấm | Chỉ cần đổi cách nhập xuất là đủ | Kiểm tra số phép toán, vòng lặp bất thường, cấu trúc dữ liệu, sau đó đo |
| MLE, quá bộ nhớ | Mức dùng bộ nhớ vượt giới hạn theo điều kiện chấm | Chỉ mảng lớn nhất là nguyên nhân | Tính toàn bộ vùng lưu trữ, bản sao, ngăn xếp và chi phí cấu trúc |
| RE, lỗi khi chạy | Chương trình gặp lỗi thực thi | Mọi lỗi RE đều là truy cập mảng | Đọc thông báo nếu có; kiểm tra chỉ số, phép chia, ngăn xếp và vòng đời dữ liệu |
| AC, được chấp nhận | Phiên bản qua bộ kiểm tra của hệ thống đó | Đã có chứng minh đầy đủ hoặc không còn điểm yếu kiểm thử | Lưu phiên bản; đối chiếu lập luận và rút bài học |

Sau một lần thất bại, dùng chu trình ngắn:

1. **Quan sát:** kết quả gì, phiên bản nào, có đầu vào gây sai hay không?
2. **Giả thuyết:** nghi ngờ cụ thể nào, dựa trên dấu hiệu nào?
3. **Phép thử phân biệt:** đầu vào nhỏ nào cho kết quả khác nhau giữa giả thuyết này và cách xử lý đúng?
4. **Sửa có chủ đích:** thay một phần có thể giải thích được.
5. **Kiểm tra hồi quy:** chạy lại ca từng sai, ca biên và các ca đã đúng trước đó.

Ví dụ, “WA nên đổi mọi `int` thành `long long`” là sửa theo đoán mò nếu chưa chỉ ra biểu thức có thể tràn. “Tổng tối đa vượt miền của kiểu hiện tại; ca gồm các giá trị lớn làm kết quả đổi dấu” là giả thuyết kiểm chứng được.

Không cần nộp lại để thử mọi suy đoán. Phản ví dụ nhỏ ở máy cá nhân thường cho biết nhiều hơn một thông báo WA nữa. Tuy nhiên, vượt qua tự kiểm tra vẫn phải ghi là tự kiểm tra, không đổi thành kết quả từ hệ thống chấm.

## 5. Tách đồng hồ tổng khỏi thời gian thực làm

### 5.1. Các đại lượng nên báo cáo

Gọi:

- `open`: mốc mở bài;
- `idea_0`: mốc ý tưởng đầu tiên có thể cài đặt;
- `submit_AC`: mốc nộp đầu tiên của phiên bản được xác nhận AC;
- `W([s,e))`: số phút thực sự làm bài đang xét trong khoảng từ `s` đến trước `e`.

Khi đó:

```text
T_tìm_ý_tưởng_đầu = W([open, idea_0))
T_sau_ý_tưởng_đầu = W([idea_0, submit_AC))
T_thực_làm_đến_AC = T_tìm_ý_tưởng_đầu + T_sau_ý_tưởng_đầu
```

`T_sau_ý_tưởng_đầu` có thể gồm cài đặt lần đầu, tự kiểm tra, chẩn đoán lỗi, sửa mã, nghĩ lại thuật toán và tối ưu. Muốn gọi một phần là “sửa lỗi”, phải có nhật ký cho phần đó.

Thời gian từ mở bài đến lần nộp đúng theo đồng hồ tổng là `submit_AC - open`. Nó cho biết bài chiếm bao lâu trong lịch thi, nhưng có thể chứa thời gian làm bài khác.

### 5.2. Cách cộng các khoảng làm việc

Giả sử đang xét một bài có các khoảng thực làm `[a_i,b_i)`. Số phút thực làm trong một đoạn `[s,e)` là:

```text
W([s,e)) = tổng max(0, min(b_i,e) - max(a_i,s))
```

Các khoảng phải không chồng nhau. Dùng khoảng nửa kín giúp mốc chuyển bài không bị tính hai lần. Nếu rời B ở phút 39 và quay lại ở phút 60, đoạn `[39,60)` không thuộc thời gian của B.

Thời gian nghỉ hoặc chỉ chờ chấm mà không làm gì cũng không phải thời gian thực làm. Nếu trong khi chờ chấm vẫn kiểm tra mã của chính bài đó, thời gian kiểm tra ấy vẫn là thực làm. Nếu chuyển sang bài khác, ghi cho bài khác. Không tính một phút cho cả hai bài.

### 5.3. Khi dữ liệu chưa đủ

- Chưa có ý tưởng: báo “chưa có ý tưởng cụ thể”, kèm thời gian đã dành cho bài.
- Đã có ý tưởng nhưng chưa AC: báo thời gian sau ý tưởng **đã dùng đến lúc dừng**, không coi đó là thời gian hoàn tất.
- Chỉ làm ngoại tuyến: báo thời gian đến phiên bản vượt qua tự kiểm tra; trạng thái vẫn “chưa chấm”.
- Quên ghi một lần chuyển bài: đánh dấu thời gian ước lượng và nguồn ước lượng; không trình bày như số đo chính xác.
- Đã xem gợi ý hoặc lời giải: ghi mốc trợ giúp; kết quả sau đó không được mô tả là tự giải hoàn toàn.

Không gán thời gian bằng 0 cho dữ liệu thiếu. Không lấy trung bình thời gian đến AC chỉ trên các bài dễ đã xong rồi kết luận cả lượt thi rất nhanh mà bỏ qua các bài còn dở.

## 6. Ví dụ phân tích một lượt thi 90 phút

**Toàn bộ số liệu trong mục này là minh họa**, không phải kết quả đã nộp lên CSES hay thành tích của người học. Giả sử phản hồi chấm đến ngay tại các mốc nộp trong ví dụ, nên không có khoảng chờ riêng cần trừ.

### 6.1. Bản ghi đầu vào

```csv
problem,opened_min,idea_min,submitted_min,verdict,first_error,next_action
A,0,5,12,WA,sai o ca bien,rut gon ca sai va kiem tra chi so
A,0,5,16,AC,khong,luu phien ban va chuyen B
B,16,24,34,WA,chua ro nguyen nhan,doi chieu voi vet can tren ca nho
C,39,48,60,AC,khong,luu phien ban va quay lai B
B,16,24,75,TLE,chua xac dinh nut that,kiem tra do phuc tap va do tren cung dau vao
B,16,24,84,AC,khong,luu phien ban va chot nhat ky
```

Bảng sự kiện bổ sung cho biết hoạt động thực tế:

| Khoảng phút | Bài | Hoạt động | Bằng chứng hoặc kết quả |
|---|---|---|---|
| [0,5) | A | Đọc và tìm ý tưởng đầu | Ghi ý tưởng ở phút 5 |
| [5,12) | A | Cài đặt và tự kiểm tra | Nộp lần 1, WA |
| [12,16) | A | Chẩn đoán và sửa lỗi chỉ số | Nộp lần 2, AC |
| [16,24) | B | Đọc và tìm ý tưởng đầu | Ghi ý tưởng ở phút 24 |
| [24,34) | B | Cài đặt và tự kiểm tra | Nộp lần 1, WA |
| [34,39) | B | Tìm nguyên nhân | Chưa kết luận; rời B ở phút 39 |
| [39,48) | C | Đọc và tìm ý tưởng đầu | Ghi ý tưởng ở phút 48 |
| [48,60) | C | Cài đặt và tự kiểm tra | Nộp lần 1, AC |
| [60,65) | B | Dựng ca nhỏ và thay ý tưởng | Ca nhỏ bác bỏ giả định cũ; ghi idea_2 |
| [65,75) | B | Cài đặt phương án mới | Nộp lần 2, TLE |
| [75,84) | B | Đo, sửa nút thắt và kiểm tra lại | Nộp lần 3, AC |
| [84,90) | Chung | Lưu mã và hoàn thiện nhật ký | Không có lần nộp mới |

Hai bảng bổ sung cho nhau: bảng nộp ghi điều quan sát tại mỗi lần nộp; bảng sự kiện giữ quá trình tìm nguyên nhân sau đó. Chẳng hạn, dòng WA của B ở phút 34 không được sửa thành “đã biết sai giả định” vì kết luận ấy chỉ xuất hiện sau khi quay lại.

### 6.2. Tự tính trước khi đọc kết quả

1. Mỗi bài tốn bao nhiêu phút thực làm đến lần nộp AC?
2. Với B, thời gian tìm ý tưởng đầu và thời gian sau ý tưởng đầu là bao nhiêu?
3. Vì sao không được gọi toàn bộ thời gian sau ý tưởng của B là sửa lỗi mã?
4. Chốt điểm thi ở phút 90. Kết quả nào cho biết có vấn đề về độ đúng, kết quả nào báo vấn đề về tài nguyên?
5. Nêu một việc luyện tiếp theo có căn cứ từ nhật ký, không chỉ từ tổng điểm.

### 6.3. Phần tự đối chiếu

| Bài | Đồng hồ từ mở đến nộp AC | Thời gian bài khác cần loại | Tìm ý tưởng đầu | Sau ý tưởng đầu | Thực làm đến AC |
|---|---:|---:|---:|---:|---:|
| A | 16 | 0 | 5 | 11 | 16 |
| B | 68 | 21 | 8 | 39 | 47 |
| C | 21 | 0 | 9 | 12 | 21 |

Đơn vị của tất cả các cột thời gian là phút.

Với B:

```text
Đồng hồ tổng:             84 - 16 = 68
Thời gian làm C:          60 - 39 = 21
Thực làm B:              68 - 21 = 47
Tìm ý tưởng đầu:          24 - 16 = 8
Sau ý tưởng đầu:          (39 - 24) + (84 - 60) = 39
Kiểm tra tổng:            8 + 39 = 47
```

Trong 39 phút sau ý tưởng đầu của B có:

- 10 phút cài đặt và tự kiểm tra phương án đầu;
- 5 phút tìm nguyên nhân trước khi chuyển bài;
- 5 phút dựng ca nhỏ và thay ý tưởng;
- 10 phút cài đặt phương án mới;
- 9 phút đo, sửa nút thắt và kiểm tra lại.

Do đó, kết luận “B mất 39 phút sửa lỗi cú pháp/chỉ số” không được dữ liệu hỗ trợ. Mốc ý tưởng đầu xuất hiện khá sớm, nhưng ý tưởng ấy cần thay đổi; phần cài đặt lại và tối ưu cũng đáng kể.

Tổng thời gian thực làm ba bài là `16 + 47 + 21 = 84` phút. Cộng 6 phút chốt nhật ký được đúng 90 phút. Đây là phép kiểm tra để phát hiện bỏ sót hoặc tính trùng khoảng.

Lượt minh họa có **3/3 điểm**, mỗi bài một điểm dù tổng cộng có sáu lần nộp. Hai WA là dấu hiệu không thỏa kiểm tra độ đúng; TLE là dấu hiệu vượt thời gian, chưa tự nó chỉ ra nguyên nhân. Tổng điểm tối đa không xóa đi bài học về một ý tưởng sai, một lỗi chỉ số và một nút thắt hiệu năng.

## 7. Phân biệt lỗi ý tưởng với lỗi cài đặt bằng phản ví dụ

Dùng một bài tổng đoạn độc lập để luyện cách phân loại, không phải lời giải cho A, B hoặc C:

- Mảng ban đầu `a = [2,1,3]`, đánh chỉ số từ 0.
- Truy vấn `sum(l,r)` trả tổng trên đoạn nửa kín `[l,r)`.
- Phép `set(i,x)` gán `a[i] = x`.
- Chuỗi thao tác: `sum(0,3)`, `set(1,4)`, `sum(0,3)`.
- Hai kết quả đúng lần lượt là `6` và `9`.

Nếu chỉ xây mảng tổng tiền tố một lần rồi dùng mãi sau cập nhật, kết quả thứ hai có thể vẫn là 6. Đây là lỗi phương án xử lý cập nhật: mã có thể làm đúng điều ý tưởng yêu cầu, nhưng ý tưởng không giữ đúng tổng khi dữ liệu đổi.

Ngược lại, xét **riêng mảng ban đầu, chưa có cập nhật**, định nghĩa:

```text
p[0] = 0
p[i+1] = p[i] + a[i]
sum(l,r) = p[r] - p[l]
```

Nếu ý tưởng đã nêu đúng công thức này nhưng mã dùng `p[r] - p[l+1]`, truy vấn `sum(1,2)` trả 0 thay vì 1. Đây là lỗi cài đặt so với đặc tả đã chọn.

Cả hai tình huống đều có thể cho WA. Chỉ đọc chữ WA không phân biệt được chúng. Nhật ký nên gắn một ca nhỏ, kết quả mong đợi, kết quả thực tế và lý do phân loại.

Khi phỏng vấn theo cặp về bài tổng đoạn, nói rõ quy ước chỉ số và phép cập nhật trước khi phân tích. Nếu người phản biện đổi yêu cầu sang cập nhật trực tuyến, hãy ghi đó là **thay đổi yêu cầu** và đo riêng thời gian thiết kế lại, không gộp thành lỗi của phương án cho bài tĩnh ban đầu.

## 8. Chuyển số đo thành một buổi luyện có mục tiêu

Chọn việc luyện từ bằng chứng, không từ nhãn kết quả riêng lẻ:

| Dấu hiệu trong nhật ký | Điều cần kiểm tra thêm | Buổi luyện tiếp theo |
|---|---|---|
| Lâu mới có phương án cụ thể | Đọc thiếu giới hạn hay thiếu mẫu thuật toán? | Đọc đề mới, viết ràng buộc, hai phương án và độ phức tạp trước khi code |
| Có hướng sớm nhưng phải thay mô hình | Lập luận đã bỏ qua giả định nào? | Tự dựng phản ví dụ cho phương án trước khi cài đặt |
| Lặp lại lỗi chỉ số hoặc khởi tạo | Có ca nhỏ kiểm tra bất biến chưa? | Viết tay ca nhỏ, theo dõi trạng thái, thêm ca hồi quy |
| TLE dù kết quả nhỏ đã đúng | Số phép toán tăng thế nào theo dữ liệu? | So sánh hai phương án trên cùng đầu vào sau khi kiểm tra độ đúng |
| Chuyển bài nhiều mà không có lý do | Đang bỏ bài có tiến triển hay mắc kẹt thật? | Ghi tiêu chí chuyển bài và đánh giá lại bằng nhật ký |
| Tự kiểm tra qua nhưng chưa có kết quả chấm | Bộ kiểm tra tự tạo bao phủ đến đâu? | Phân biệt kết luận local với xác nhận của hệ thống |

Với ví dụ trên, một mục tiêu có căn cứ là: “Trước khi cài đặt bài mới, dành một bước ngắn để tìm ca bác bỏ giả định và ước lượng số phép toán”. Chưa có dữ liệu để kết luận người học “yếu mọi dạng quy hoạch động” hay “không biết đồ thị”.

Nếu so sánh hai phương án, ghi cùng đầu vào, môi trường chạy, cách đo và kiểm tra độ đúng trước. Bảng có thể dùng:

| Phương án | Đầu vào/seed | Kết quả khớp đối chứng? | Thời gian chạy | Bộ nhớ | Nguồn kết quả |
|---|---|---|---|---|---|
| Phương án 1 | Điền sau khi đo | Điền sau khi kiểm tra | Điền số đo và đơn vị | Điền số đo và đơn vị | Tự đo |
| Phương án 2 | Giống phương án 1 | Điền sau khi kiểm tra | Điền số đo và đơn vị | Điền số đo và đơn vị | Tự đo |

Không dùng hai đầu vào khác nhau để tuyên bố phương án sau nhanh hơn. Không so thời gian chạy trên máy cá nhân với thời gian hệ thống chấm như thể đó là cùng điều kiện.

## 9. Hoàn tất hồ sơ sau lượt thi

Trong tình huống **thi-thu-90-phut**, hồ sơ cần giữ được mối liên hệ từ lần nộp đến nguyên nhân:

- Nhật ký từng lần nộp và các lần chuyển bài, dừng bài.
- Mã nguồn tương ứng với các phiên bản quan trọng, nhất là bản gây sai và bản đã sửa.
- Bộ sinh ca thử cùng seed hoặc cách tái tạo.
- Một phản ví dụ đã rút gọn, có đầu ra mong đợi và đầu ra thực tế.
- Bảng đo hai phương án trên cùng đầu vào, ghi rõ số đo tự kiểm tra hay kết quả từ hệ thống chấm.
- Bảng thời gian theo bài và kết luận luyện tập có bằng chứng.

Với bài bỏ dở, tự dựng lời giải trước khi xem gợi ý. Nếu đã xem, đánh dấu có trợ giúp. Mã hoàn thiện sau phút 90 có thể rất có giá trị học tập nhưng phải để ngoài điểm thi.

Sau bảy ngày, làm lại từ tệp trống. Ghi số bài tự giải trên số bài đã thử và thời gian đến lần nộp đúng theo từng chủ đề. Giữ riêng nhãn **làm lại đề đã biết** và **giải đề mới**; nhớ lời giải cũ có thể rút ngắn thời gian tìm ý tưởng mà chưa chứng minh khả năng nhận dạng bài mới đã tiến bộ.

## 10. Checklist chốt phân tích

- [ ] Mỗi lần nộp có một dòng riêng và truy lại được phiên bản mã.
- [ ] Mốc ý tưởng đầu không bị sửa theo kết quả cuối.
- [ ] Có nhật ký chuyển bài để loại thời gian làm bài khác.
- [ ] “Sau ý tưởng” không bị gọi chung là “sửa lỗi”.
- [ ] Kết luận nguyên nhân có ca thử, lập luận hoặc số đo hỗ trợ.
- [ ] Bài chưa AC, bài chưa chấm và bài có trợ giúp được ghi đúng nhãn.
- [ ] Điểm trong 90 phút tách khỏi kết quả hoàn thiện sau thi.
- [ ] Thời gian các khoảng cộng lại hợp lý, không bỏ sót hoặc tính trùng.
- [ ] Có một thay đổi cụ thể sẽ thử ở buổi luyện tiếp theo.

**Nguyên tắc cốt lõi:** giữ nguyên lịch sử từng lần nộp, đo theo thời gian thực làm, rồi dùng phản ví dụ và số đo để giải thích vì sao thời gian đã đi vào phần việc đó.
