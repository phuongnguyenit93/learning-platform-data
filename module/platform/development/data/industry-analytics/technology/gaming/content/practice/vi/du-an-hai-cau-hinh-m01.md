---
chapters:
  - "Tình huống phân tích"
  - "Dự án màn gián đoạn"
  - "Dự án cân đối mùa"
  - "Dự án điều chỉnh"
---

# Màn L07 có cần điều chỉnh trước mùa mới?

Dữ liệu mô phỏng dưới đây độc lập với bài L03 và L04. Giờ địa phương UTC+7, năm 2027. Mùa M01 kéo dài từ đầu tháng 4 đến trước 00:00 ngày 01/05. Sổ đầu kỳ không thay đổi cho tới ngày 28/04. Cấu hình mới bắt đầu thử lúc 08:00 ngày 29/04. Chốt tiến độ lúc 00:00 ngày 01/05, nhận bút toán đến muộn tới trước 00:00 ngày 03/05. Mọi khoảng thời gian lấy đầu, bỏ cuối.

## Hồ sơ và hành trình

Mỗi người hoàn thành L06 trong một lượt ngày 28/04 bằng cấu hình cũ. Đợt mở L07 có lịch riêng cho từng người. Cột progress là số mốc đã đạt trước đợt thử, prior_attempts là số lượt trong bảy ngày liền trước. Việc phân nhóm được thực hiện tại lúc mở khóa. assigned là cấu hình chỉ định, applied là cấu hình thực sự nhận trong toàn bộ lượt L07. C08 phải quay về v1 do thiết bị chưa hỗ trợ.

```csv
player,platform,build,guild,progress,prior_attempts,assigned,applied,unlocked_at
C01,android,10,A,6,8,v1,v1,2027-04-29 08:00
C02,android,10,A,6,8,v2,v2,2027-04-29 08:00
C03,ios,11,B,6,6,v1,v1,2027-04-29 08:00
C04,ios,11,B,6,6,v2,v2,2027-04-29 08:00
C05,ios,10,C,7,9,v1,v1,2027-04-29 08:00
C06,ios,10,C,7,9,v2,v2,2027-04-29 08:00
C07,android,11,D,7,5,v1,v1,2027-04-29 08:00
C08,android,11,D,7,5,v2,v1,2027-04-30 21:00
```

Một dòng là một lượt L07. Khi thắng, L08 mở ngay lúc kết thúc. Cột next_start ghi lần đầu chơi L08 nếu đã quan sát được. Giữ kết quả chưa có ở trạng thái chờ. load_error là lần đã bắt đầu nhưng không hoàn tất vì lỗi tải. Chỉ win và loss đi vào mẫu số tỷ lệ thắng theo lượt có kết quả gameplay.

```csv
attempt,player,started_at,ended_at,result,next_start
K01,C01,2027-04-29 08:05,2027-04-29 08:10,win,2027-04-29 08:25
K02,C02,2027-04-29 08:06,2027-04-29 08:12,win,2027-04-29 08:18
K03,C03,2027-04-29 08:10,2027-04-29 08:13,load_error,
K04,C03,2027-04-29 09:11,2027-04-29 09:14,loss,
K05,C04,2027-04-29 08:12,2027-04-29 08:16,loss,
K06,C04,2027-04-29 12:30,2027-04-29 12:36,win,2027-04-29 12:51
K07,C05,2027-04-29 08:14,2027-04-29 08:18,loss,
K08,C05,2027-04-29 14:00,2027-04-29 14:04,win,
K09,C06,2027-04-29 08:16,2027-04-29 08:21,win,2027-04-29 09:21
K10,C07,2027-04-29 08:18,2027-04-29 08:19,load_error,
K11,C07,2027-04-29 11:00,,pending,
K12,C08,2027-04-30 21:07,2027-04-30 21:10,loss,
```

## Đá sao trong kho

Mỗi lượt thắng đầu tiên ở L07 sinh một quyền 10 đá, lấy mã lượt thắng làm mã quyền. B06 là quyền thưởng thêm 20 đá của C06 từ sự kiện đăng nhập ngày 30/04, độc lập với cấu hình L07. Mỗi dòng sổ là một bút toán. origin là mùa phát sinh quyền, kể cả khi ghi nhận sau giờ đóng. Mọi giao dịch có hiệu lực lúc posted_at. Dùng ref để ghép các vế chuyển và truy nguyên hiệu chỉnh. Cột kind nêu riêng trường hợp hoàn khoản cấp thừa.

```csv
entry,player,origin,posted_at,kind,ref,delta
Z01,C01,M01,2027-04-29 08:11,reward,K01,10
Z02,C02,M01,2027-04-29 08:13,reward,K02,10
Z03,C06,M01,2027-04-29 08:22,reward,K09,10
Z04,C04,M01,2027-04-29 12:37,reward,K06,10
Z05,C04,M01,2027-04-29 12:38,reward,K06,10
Z06,C02,M01,2027-04-29 13:00,transfer,MV1,-6
Z07,C03,M01,2027-04-29 13:00,transfer,MV1,6
Z08,C01,M01,2027-04-29 18:00,spend,SHOP1,-4
Z09,C04,M01,2027-04-30 09:00,correction,K06,-10
Z10,C06,M01,2027-04-30 10:00,bonus,B06,20
Z11,C05,M01,2027-04-30 17:00,spend,SHOP2,-8
Z12,C02,M01,2027-05-01 00:00,expiry,EXP1,-4
Z13,C05,M01,2027-05-01 07:00,reward,K08,10
```

Ảnh chụp kho độc lập, lần lượt tại đầu mùa, ngay trước giờ đóng và ngay trước mốc 03/05. Đá chưa hết hạn giữ nguyên sang tháng 5. So sánh từng người trước khi gộp theo nhóm.

```csv
player,opening,before_close,after_settlement
C01,5,11,11
C02,5,9,5
C03,10,16,16
C04,10,20,20
C05,15,7,17
C06,15,45,45
C07,20,20,20
C08,20,20,20
```

## Ba hồ sơ cần bàn giao

1. **Màn gián đoạn.** Dựng phễu L06 → mở L07 → bắt đầu → thắng → bắt đầu L08. Báo cáo riêng lượt lỗi, chờ, người quay lại và người chưa đi tiếp. Đối chiếu tỷ lệ tính trên cả tập với tập đã có đủ 24 giờ kể từ mở khóa. Chỉ dùng dữ liệu trong 24 giờ đầu khi so sánh cùng cửa sổ. Kiểm tra build 11 theo từng nền tảng trước khi quy lỗi cho thiết kế màn.
2. **Cân đối mùa.** Dựng số dư từng người theo posted_at và entry. Đếm quyền, phát hiện cấp lại, bù trừ và khoản đến muộn. Cảnh báo nếu một người tăng ròng hơn 10 đá trước giờ đóng. So sánh C05 với C06 sau cùng 48 giờ từ lúc mở khóa, giới hạn thời gian ghi nhận đến thời điểm có dữ liệu. Tính lại nếu tách thưởng đăng nhập. Với ca chuyển kho riêng, kho chung có 12, nhân vật có 3. Chuyển 5 từ kho chung sang nhân vật rồi đảo cả hai vế. Không cộng ca này vào sổ đá sao.
3. **Điều chỉnh.** So sánh theo phân nhóm ban đầu và theo cấu hình nhận thực tế. Ghép các cặp cùng nền tảng, tiến độ và lịch sử trước thử. Thử bỏ cặp thiếu thời gian theo dõi. Kiểm tra giao dịch MV1, quan hệ bang hội và khoản B06. Nêu giới hạn của nhóm nhỏ, chọn chỉ số cần theo dõi thêm và điều kiện hoãn mở rộng.

## Tự đối chiếu

- Phễu trước giờ đóng có 8 người vượt L06, 8 mở và bắt đầu L07, 5 vượt L07, 4 bắt đầu L08. Ba người thắng ngay lần đầu. Có 12 lượt gồm 5 thắng, 4 thua, 2 lỗi tải và 1 chờ. Tỷ lệ thắng trên lượt có kết quả gameplay là 5/9. Năm người thắng cần lần lượt 1, 1, 2, 2 và 1 lượt theo thứ tự mã người. Chỉ giữ năm người này sẽ bỏ mất C03, C07 và C08. Chưa quan sát C05 chơi L08, không gán thời gian chờ bằng 0.
- Trước giờ đóng, có 5/8 người thắng. Theo chỉ định, v1 đạt 2/4 và v2 đạt 3/4. Theo cấu hình thực nhận, v1 đạt 2/5 và v2 đạt 3/3 vì C08 được chỉ định v2 nhưng dùng v1.
- **Đủ 24 giờ theo từng người.** C01–C07 đã có 40 giờ quan sát, C08 mới có 3 giờ. Với mỗi người đủ thời gian, chỉ đếm lượt thắng kết thúc từ lúc mở khóa đến trước lúc mở khóa cộng 24 giờ. Cả năm người thắng đều đạt trong khoảng này. Theo chỉ định, v1 đạt 2/4 và v2 đạt 3/3, gộp lại là **5/7**. C07 vẫn ở mẫu số dù chưa có lượt thắng.
- **Đủ 24 giờ theo cặp.** C07 và C08 thuộc cặp D. Khi cần giữ đủ hai thành viên, loại cả cặp D. Ba cặp A, B, C còn lại có 2/3 người thắng ở v1 và 3/3 ở v2, gộp lại là **5/6**. Hai lỗi tải đều trên build 11, một ở iOS và một ở Android. C02 và C03 trao đổi đá qua ranh giới phân nhóm. Chưa thể kết luận nguyên nhân hay hiệu quả từ mẫu này.
- Sổ đầu mùa có 100 đá. Trước khi đóng, năm dòng reward cộng 50, gồm hai dòng cho K06 nhưng chưa có K08. Hiệu chỉnh trừ 10, thưởng thêm 20, tiêu 12, chuyển nội bộ ròng 0, còn 148. Sau đóng trừ 4 hết hạn rồi cộng 10 đến muộn, còn 154. Chỉ C06 tăng quá 10 trước giờ đóng. Đến hết 48 giờ đầu, C05 tăng 2 và C06 tăng 30. Bỏ B06 thì C06 tăng 10. Hai kho của bài riêng luôn có tổng 15 sau mỗi cặp bút toán.

## Hai bài kiểm tra biến động cơ cấu

- Trước bản vá, 10 người bắt đầu, 4 người thắng ngay và 3 người thắng khi chơi lại. Tổng 16 lượt có kết quả, mỗi người chỉ thắng một lần. Sau bản vá có 10 người, 8 người từng thắng, 24 lượt có kết quả và 8 lượt thắng. Tỷ lệ từng thắng tăng từ 70% lên 80%, còn tỷ lệ thắng theo lượt giảm từ 7/16 xuống 8/24.
- Thử độc lập với 10 người cũ, mỗi người giữ 8 đá ở cả hai kỳ. Kỳ sau có thêm 5 người mới, mỗi người 12 đá. Tổng tăng từ 80 lên 140 dù nhóm cũ không đổi. Trong một thử nghiệm khác, hai nhóm có số dư đầu kỳ trung bình 5 và 15, số dư cuối kỳ 12 và 20. So sánh mức tăng 7 và 5 trước khi suy luận từ mức cuối kỳ.
