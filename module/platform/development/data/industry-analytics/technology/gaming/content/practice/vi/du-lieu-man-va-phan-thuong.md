---
chapters:
  - "Bộ dữ liệu lượt chơi"
  - "SQL phân tích màn chơi"
  - "SQL đối soát tài nguyên"
  - "Báo cáo game với Power BI"
---

# Màn L03, L04 và sổ thưởng mùa M01

Dữ liệu giả lập của Hành Trình Sao. Mọi giờ trong hai bảng đầu thuộc ngày 12/04/2027, UTC+7. Tài khoản A01 đến A12 đều mở khóa L03 lúc 08:00. A11 và A12 chưa chơi. Mọi lượt bắt đầu trước 09:30 dùng cấu hình v1, từ 09:30 dùng v2. Các tài khoản vượt L03 mở L04 ngay sau khi máy chủ nhận kết quả thắng hợp lệ đầu tiên.

## Lượt thử và kết quả

Lưu bảng đầu thành `starts.csv`. Bảng thứ hai là nhật ký kết thúc. Ghép bằng `attempt_id` để bổ sung giờ kết thúc và kết quả vào `attempts.csv` tại mỗi mốc chốt. Tất cả lượt bắt đầu đều đã được ghi nhận ngay. Lọc nhật ký theo `received_at` trước khi loại bản gửi lại cùng `event_id`. Giữ lượt chưa nhận được kết quả ở trạng thái chờ.

```csv
player_id,attempt_id,level_id,config_version,started_at
A01,R01,L03,v1,09:00
A02,R02,L03,v1,09:01
A03,R03,L03,v1,09:02
A04,R04,L03,v1,09:03
A05,R05,L03,v1,09:04
A06,R06,L03,v1,09:05
A07,R07,L03,v1,09:06
A08,R08,L03,v1,09:07
A09,R09,L03,v1,09:08
A10,R10,L03,v1,09:09
A05,R11,L03,v1,09:25
A06,R12,L03,v2,09:30
A07,R13,L03,v2,09:31
A08,R14,L03,v2,09:32
A09,R15,L03,v2,09:33
A10,R16,L03,v2,09:34
```

```csv
event_id,attempt_id,ended_at,result,received_at
E01,R01,09:03,win,09:03
E02,R02,09:04,win,09:04
E03,R03,09:05,win,09:05
E04,R04,09:06,win,09:06
E05,R05,09:07,loss,09:07
E06,R06,09:08,loss,09:08
E07,R07,09:09,loss,09:09
E08,R08,09:10,loss,09:10
E09,R09,09:11,loss,09:11
E10,R10,09:12,loss,09:12
E11,R11,09:28,win,09:28
E11,R11,09:28,win,09:29
E12,R12,09:33,win,09:33
E14,R14,09:35,loss,09:35
E15,R15,09:36,loss,09:36
E16,R16,09:37,loss,09:37
E13,R13,09:34,win,10:15
```

Chốt hai lần, chỉ lấy dữ liệu nhận trước 10:00 rồi trước 11:00. Tính số người chơi, số lượt có kết quả, tỷ lệ vượt ngay, từng vượt và tỷ lệ thắng theo lượt đã kết thúc. Trong báo cáo Power BI, so sánh hai lần chốt và cho phép mở chi tiết R13. Chưa đủ cơ sở kết luận v2 dễ hơn hay khó hơn vì chỉ những người đã trượt mới xuất hiện trong nhóm thử lại.

## Đối soát tài sản

Ba tài khoản P01, P02, P03 thuộc tình huống nghiệp vụ riêng, không tham gia mẫu L03. Thứ tự ghi sổ nằm trong cột `seq`. P01 hoàn tất T01 và gửi lại yêu cầu cho cùng quyền Q01 sau khi mất phản hồi. Hai yêu cầu mua khác mã đều có giá 100 vàng. Chỉ ghi giao dịch thực sự phát sinh vào sổ. P02 dùng hết thưởng hạng hai trước khi bị hủy 100 điểm. P03 được nâng hạng. Khoản cần thu hồi được ghi riêng theo đơn vị ngọc.

```csv
seq,tx_id,account,asset,delta,reason,ref
1,X01,P01,gold,50,opening,OPEN
2,X02,P01,gem,20,opening,OPEN
3,X03,P01,ticket,2,opening,OPEN
4,X04,P01,ticket,-1,entry,T01
5,X05,P01,gold,100,reward,Q01
6,X06,P01,gold,-100,purchase,BUY01
7,X07,P02,gem,50,rank_reward,M01_V1
8,X08,P02,gem,-50,upgrade,UP01
9,X09,P02,gem_due,50,recovery,M01_V2
10,X10,P03,gem,50,rank_reward,M01_V2
11,X11,shared,item,12,opening,OPEN
12,X12,player,item,3,opening,OPEN
13,X13,shared,item,-5,transfer,MOVE01
14,X14,player,item,5,transfer,MOVE01
15,X15,player,item,-5,reversal,UNDO01
16,X16,shared,item,5,reversal,UNDO01
```

Dựng số dư theo tài khoản và loại tài sản. Đối chiếu từng lần chuyển khi đã có đủ hai vế. Thử riêng ba biến thể trên bản sao dữ liệu gốc. Bỏ X05 để tìm quyền chưa cấp, thêm một giao dịch khác mã cùng quyền Q01 để tìm cấp trùng, thay Q01 bằng Q99 chưa có trong danh sách quyền để tìm khoản thiếu nguồn.

Với hai kho, `tx_id` là mã từng bút toán, còn `ref` là mã chung để ghép hai vế của một lần chuyển hoặc hoàn. Với P01, dùng khóa mùa, tài khoản và nhiệm vụ để đối chiếu yêu cầu dưới đây với các dòng có lý do `reward`. Sổ P01–P03 thuộc mùa M01. T01 tạo đúng một quyền nhận Q01 trị giá 100 vàng cho P01.

```csv
season_id,account,quest_id,match_id,request_id,response,returned_tx_id
M01,P01,Q01,T01,P01-1,lost,
M01,P01,Q01,T01,P01-2,confirmed,X05
```

Vẽ biểu đồ thác nước cho riêng vàng của P01. Đầu kỳ 50, thưởng 100, mua hàng trừ 100, cuối kỳ 50. Đối chiếu với X01, X05 và X06. Số dư cuối đúng vẫn có thể che khuất giao dịch lỗi, nên kiểm tra từng quyền và từng bút toán.

## Nối lượt chơi với giao dịch và lọc nhiều màn

Giữ nguyên dữ liệu trên để tái hiện kết quả cũ. Dùng phần mở rộng này khi học nối dữ liệu, đối soát theo thời gian và làm báo cáo Power BI. Tất cả giờ dưới đây cùng ngày 12/04/2027, UTC+7, mùa M01. Tách sổ P01–P03 và hai kho khỏi báo cáo người chơi A01–A12.

**Bảng mở khóa.** Tạo 12 dòng L03 với mã A01 đến A12, giờ 08:00, phiên bản v1 và mùa M01. Với L04, mỗi tài khoản thắng L03 có một dòng mở khóa tại lần đầu máy chủ nhận được kết quả thắng hợp lệ. Lấy giờ nhận sớm nhất của sự kiện gốc, kể cả khi bản gửi lại đến sau. Chọn phiên bản theo giờ mở khóa. Kiểm tra A05 mở L04 lúc 09:28, A07 mở lúc 10:15.

**Lượt L04.** Tách sáu dòng sau thành hai bảng theo cấu trúc lượt bắt đầu và nhật ký kết thúc ở trên rồi ghép dọc với dữ liệu L03. Gắn mùa M01 cho cả hai màn. Lọc theo thời gian bắt đầu trước mỗi mốc chốt, kể cả khi kết quả chưa về.

```csv
player_id,attempt_id,level_id,config_version,started_at,event_id,ended_at,result,received_at
A01,R17,L04,v2,09:40,E17,09:43,loss,09:44
A01,R18,L04,v2,09:48,E18,09:51,win,09:51
A02,R19,L04,v2,09:50,E19,09:53,win,09:54
A05,R20,L04,v2,09:55,E20,09:58,loss,10:04
A06,R21,L04,v2,10:05,E21,10:09,win,10:09
A07,R22,L04,v2,10:20,E22,10:22,loss,10:22
```

**Quyền nhận thưởng.** Trong bài này chỉ sáu lượt thắng được liệt kê sau đây thuộc chương trình thưởng khám phá. Bảng quyền là căn cứ độc lập, mỗi dòng là một quyền. Liên kết theo mùa, người chơi và lượt, kiểm tra cả màn lẫn phiên bản trước khi gắn giao dịch. Số vàng mở đầu của các tài khoản A là 0.

```csv
grant_id,season_id,player_id,attempt_id,level_id,config_version,expected_gold,eligible_at
G01,M01,A01,R01,L03,v1,20,09:03
G02,M01,A02,R02,L03,v1,20,09:04
G03,M01,A05,R11,L03,v1,20,09:28
G04,M01,A01,R18,L04,v2,30,09:51
G05,M01,A02,R19,L04,v2,30,09:54
G06,M01,A06,R21,L04,v2,30,10:09
```

**Nhật ký yêu cầu.** Mỗi dòng là một lần người chơi gửi yêu cầu. Hai lần gửi cùng quyền có thể trả về cùng một giao dịch. Dòng chưa có kết quả để trống mã giao dịch.

```csv
request_id,grant_id,requested_at,result,tx_id
N01,G01,09:04,confirmed,Y01
N02,G02,09:05,confirmed,Y02
N03,G03,09:29,response_lost,
N04,G03,09:30,confirmed,Y03
N05,G04,09:52,confirmed,Y04
N06,G05,09:55,confirmed,Y05
N07,G06,10:10,confirmed,Y06
```

**Sổ vàng.** Mỗi dòng là một bút toán riêng. `occurred_at` là lúc phát sinh, `posted_at` là lúc sổ báo cáo nhận bút toán. Y07 là khoản bù riêng được duyệt theo quyết định D01 cho A01 do gián đoạn ở L04. Khoản bù không thay đổi định mức thưởng chính của G04.

```csv
tx_id,grant_id,season_id,player_id,config_version,occurred_at,posted_at,kind,delta_gold,decision_id
Y01,G01,M01,A01,v1,09:04,09:04,reward,20,
Y02,G02,M01,A02,v1,09:05,09:05,reward,20,
Y03,G03,M01,A05,v1,09:29,09:29,reward,20,
Y04,G04,M01,A01,v2,09:52,09:52,reward,30,
Y05,G05,M01,A02,v2,09:55,10:06,reward,30,
Y06,G06,M01,A06,v2,10:10,10:10,reward,30,
Y07,G04,M01,A01,v2,10:12,10:13,adjustment,5,D01
```

### Bài làm và kết quả kiểm tra

1. Chốt theo `posted_at` trước 10:00 và trước 11:00. Số dư toàn nhóm lần lượt là 90 và 155 vàng. Mức tăng 65 gồm 30 đến muộn từ Y05, 30 mới phát sinh từ Y06 và 5 điều chỉnh từ Y07. Tại 10:00, G05 có xác nhận nhưng chưa vào sổ báo cáo, chưa đủ căn cứ để cấp bù.
2. Tổng hợp riêng yêu cầu và bút toán theo quyền rồi nối vào lượt chơi. G03 có hai yêu cầu nhưng chỉ một lần cộng 20. G04 có một yêu cầu, hai bút toán và tổng cộng 35 vàng. Tại 11:00 có 6 quyền, 7 yêu cầu, 6 bút toán thưởng và một khoản điều chỉnh. Nối thẳng hai bảng theo quyền rồi cộng tiền sẽ đếm lặp 20 vàng của G03.
3. Trong Power BI, dùng các chiều người chơi, mùa, màn và phiên bản để lọc bảng lượt và bảng giao dịch theo cùng khóa. Suy ra màn của giao dịch từ bảng quyền. Mở chi tiết A01 để kiểm tra 3 lượt, 2 quyền và 55 vàng. Lọc riêng v2 cho A05 phải thấy R20 nhưng không thấy khoản thưởng v1 từ R11.
4. Trước 10:00, L04 có 4 lượt bắt đầu, 3 kết quả và 2 lượt thắng. Trước 11:00, L04 có 7 người mở khóa, 5 người bắt đầu, 6 lượt và 3 người vượt. Chọn cả hai màn ở lần chốt cuối được 22 lượt, 10 người bắt đầu và 7 người từng thắng ít nhất một màn. Không cộng số người riêng biệt của hai màn.

### Kiểm tra phễu khi đổi cấu hình

Tạo hai trường riêng cho phiên bản lúc mở khóa và phiên bản đầu lượt. Với phễu, giữ một dòng cho mỗi bộ mùa, người chơi và màn đã mở khóa. Nối trái kết quả đã gom theo cùng bộ khóa. Giữ nguyên phiên bản mở khóa qua các bước bắt đầu, từng vượt và mở màn kế tiếp. Chỉ dùng sự kiện đã nhận trước mốc chốt. Khi phân tích độ khó, nhóm từng lượt theo phiên bản lúc bắt đầu.

| Màn và nhóm mở khóa trước 11:00 | Mở khóa | Bắt đầu | Từng vượt | Mở màn kế |
|---|---:|---:|---:|---:|
| L03 v1 | 12 | 10 | 7 | 7 |
| L04 v1 | 5 | 3 | 2 | Chưa theo dõi |
| L04 v2 | 2 | 2 | 1 | Chưa theo dõi |

A01, A02 và A05 mở L04 dưới v1 rồi bắt đầu dưới v2. Tỷ lệ bắt đầu đúng là 3/5 và 2/2 theo nhóm mở khóa, toàn màn là 5/7. Chia cả 5 người chơi v2 cho 2 người mở khóa v2 sẽ ra 250% do trộn hai tập. Không suy ra tỷ lệ mở L05 khi chưa theo dõi màn này. L03 không có ai mở khóa dưới v2 nhưng có 5 lượt chơi lại dưới v2, trong đó 2 lượt thắng. Hiển thị trống nếu mẫu số bằng 0.

Khi kiểm tra hai kho, lọc riêng chuyển và hoàn. Mỗi mã `ref` phải có hai tài khoản khác nhau, cùng loại tài sản và tổng biến động bằng 0. MOVE01 gồm X13 và X14, UNDO01 gồm X15 và X16. Ghép theo `tx_id` sẽ không tìm thấy cặp nào. Thử bỏ X14 để kiểm tra khả năng phát hiện chuyển thiếu một vế.

## Mốc tự kiểm tra riêng cho L03 và sổ P01–P03

- Trước 10:00 có 16 lượt bắt đầu, 15 lượt có kết quả, 6 lượt thắng và 1 lượt chờ. E11 chỉ được tính một lần.
- Trước 11:00 có 4/10 người vượt ngay, 7/10 người từng vượt, 7/16 lượt thắng. Nếu mẫu số là toàn bộ người mở khóa thì tỷ lệ từng vượt là 7/12.
- P01 còn 50 vàng, 20 ngọc và 1 vé. P02 còn 0 ngọc khả dụng, phải thu hồi 50 ngọc. P03 có 50 ngọc. Hai kho lần lượt có (12, 3), (7, 8) và (12, 3).
