---
lessons:
  - "Thiết kế điều kiện tham gia và điều kiện loại trừ"
  - "Kết hợp nhiều điều kiện và xử lý nhóm chồng lấn"
  - "Kiểm tra quy mô, độ bao phủ và công bằng trước kích hoạt"
  - "Quy định thời điểm mở, đóng, gia hạn và nhận thưởng"
  - "Xử lý múi giờ, giờ mùa hè và thời điểm đặt lại"
  - "Thiết kế luồng kết thúc, quyết toán và đóng sự kiện"
  - "Thiết kế vé mùa, nhánh miễn phí và nhánh trả phí"
  - "Xử lý phần thưởng chưa nhận và vật phẩm hết hiệu lực"
  - "Định nghĩa điều kiện nhận, giới hạn và hạn sử dụng"
  - "Bảo đảm cấp thưởng đúng một lần khi yêu cầu bị gửi lại"
  - "Thiết kế gói vật phẩm, khuyến mãi và cửa hàng sự kiện"
  - "Đặt giá, giới hạn mua và thời gian hiển thị ưu đãi"
  - "Phối hợp ưu đãi với vé mùa, phần thưởng và nội dung"
  - "Quản lý điều kiện mở khóa, hết hàng và làm mới cửa hàng"
  - "Xử lý giao dịch chậm, thất bại và quyền lợi chưa cấp"
  - "Thiết kế mô hình cấu hình sự kiện và các tham số vận hành"
  - "Quản lý môi trường phát triển, kiểm thử và vận hành thật"
  - "Quản lý phiên bản cấu hình và lịch sử thay đổi"
  - "Kiểm soát quyền chỉnh sửa, phê duyệt và xuất bản"
  - "Kiểm tra ràng buộc và phụ thuộc trước khi phát hành"
  - "Lập lịch kích hoạt và đồng bộ cấu hình giữa hệ thống"
  - "Triển khai theo tỷ lệ, khu vực hoặc nhóm máy chủ"
  - "Quản lý cờ tính năng và công tắc dừng khẩn cấp"
  - "Xử lý bộ nhớ đệm, cấu hình cũ và máy khách ngoại tuyến"
  - "Quay lui cấu hình và xác minh trạng thái sau phát hành"
  - "Lập kế hoạch kiểm thử theo rủi ro và phạm vi sự kiện"
  - "Chuẩn bị tài khoản, dữ liệu và nhóm người chơi thử nghiệm"
  - "Kiểm thử thời gian mở, đóng và các ranh giới lịch"
  - "Kiểm thử điều kiện tham gia, nhiệm vụ và tiến trình"
  - "Kiểm thử phần thưởng, cửa hàng và luồng thanh toán"
  - "Kiểm thử thay đổi nhóm, đổi thiết bị và kết nối gián đoạn"
  - "Diễn tập phát hành, dừng sự kiện và phục hồi"
  - "Thực hiện kiểm tra sẵn sàng và nghiệm thu trước mở"
  - "Đồng bộ thể lệ, lịch và phần thưởng trên mọi kênh"
  - "Xử lý yêu cầu thiếu thưởng, mất tiến trình và lỗi mua hàng"
  - "Thiết lập trực vận hành, đầu mối và tuyến báo động"
  - "Lưu dấu vết phê duyệt, thay đổi và quyết định vận hành"
---

# Hồ sơ diễn tập từ mở đến đóng mùa M01

Hành Trình Sao dùng hai môi trường thử độc lập, một cho PlayFab và một cho Unity. Dựng lại cùng dữ liệu ở mỗi nơi. Có thể đối chiếu trên bảng tính nếu chưa có tài khoản dịch vụ. Mọi mã là giả lập. Không gửi thông báo hay phát quà thật. Ca này độc lập với ca 1.000 tài khoản S.

## Lịch vận hành và tập người chơi

Theo UTC+7, M01 mở lúc 00:00 ngày 01/04/2027 và đóng đúng 00:00 ngày 01/05/2027, tương ứng 17:00 UTC ngày 31/03 và 30/04. Lấy mốc đầu, loại mốc cuối. Bán gói đến trước 22:00 ngày 30/04. Dừng tích điểm vé mùa và nhận thưởng mới khi mùa đóng. Mỗi tài khoản hoàn thành Q01 chỉ được 100 vàng một lần. Mua gói hay sở hữu vé không phải điều kiện nhận Q01.

```csv
account,environment,level,build,qa,completed,opening_gold
P01,test,6,42,1,1,50
P02,test,5,42,0,1,20
P03,test,4,42,1,1,15
P04,test,8,41,1,1,70
P05,live,9,42,1,1,40
P06,test,6,43,0,0,30
```

Chỉ thao tác trên test, cấp từ 5, build từ 42. P05 là đối chứng ngoài môi trường thử. Cờ qa chỉ phân biệt thông báo nội bộ. Trước giờ mở, mọi tài khoản thấy season_banner bằng off. Trong mùa, áp dụng hai quy tắc sau cho 100% nhóm đủ điều kiện của mỗi quy tắc. Mức ưu tiên cao thắng khi cùng sửa một khóa.

```csv
rule,segment,key,value,precedence
BASE,eligible,season_banner,open,low
PREVIEW,eligible_and_qa,season_banner,preview,high
```

Gói SHOP01 giá 20 ngọc, giới hạn một lần, gồm một trang phục và 30 điểm vé mùa. Bậc 1 của vé miễn phí cần 20 điểm và nhận 5 ngọc một lần. Không cấp thêm điểm khi gửi lại cùng giao dịch. Trước mở bán, thử số dư 19 và 20 ngọc, mua sát hạn, mua lặp và nhận bậc hai lần. Khi đóng, điểm vé hết hiệu lực, trang phục đã giao được giữ lại. Phần thưởng vé chưa nhận hết hạn theo thể lệ giả lập.

## Diễn tập công cụ

1. Trong PlayFab, dựng phân nhóm theo các thuộc tính thử, so tài khoản vào và ra khỏi nhóm. Lập lịch tác vụ kiểm kê lúc mở và đóng theo UTC. Đọc lịch sử mô phỏng dưới đây trước khi đề xuất chạy lại. Không dùng thao tác cấp thưởng để thử lịch.
2. Trong Unity Remote Config, đặt giá trị mặc định off. Tạo hai Game Overrides theo bảng, kiểm tra tài khoản trùng nhóm, tài khoản ngoài nhóm và thời điểm làm mới cấu hình. Tắt PREVIEW, sau đó tắt cả hai. Chụp lại giá trị trước và sau khi tải lại. Nếu dùng ngày diễn tập khác, dịch đồng đều mọi mốc và ghi độ lệch.
3. Lập bảng kiểm tra việc mở, đóng, mua, nhận, mất mạng và thay thiết bị. Soạn thông báo ghi giờ, điều kiện nhận, hướng dẫn lấy lại kết quả cũ. Trưởng ca quyết định dừng mở rộng nếu cấu hình đến sai nhóm hoặc có thưởng lặp. Người trực kỹ thuật xác nhận cảnh báo trong 5 phút, quá hạn thì báo trưởng ca. Lập biên bản gồm người duyệt, phiên bản, giá trị cũ và mới, giờ kiểm tra lại cùng kết quả.

```csv
run,task,scheduled_utc,started_utc,finished_utc,state,output
S1,opening,2027-03-31 17:00,2027-03-31 17:01,2027-03-31 17:02,done,OPEN-1
S2,closing,2027-04-30 17:00,2027-04-30 17:03,,running,
S3,closing,2027-04-30 17:00,2027-04-30 17:03,2027-04-30 17:06,done,CLOSE-1
```

S2 và S3 là hai lần đọc trạng thái của cùng một lần chạy, khóa đối chiếu là task và scheduled_utc. Cột run là mã dòng nhật ký. Tại 17:04 UTC chỉ biết S2. Không suy ra tác vụ thất bại vì chưa có đầu ra. Kiểm tra lại lúc 17:07 UTC.

## Yêu cầu Q01 quanh ranh giới mùa

Mỗi dòng là ca độc lập, đặt lại dữ liệu sau mỗi ca. P01 đã có quyền hợp lệ trong các ca thử thời gian. Cột prior là trạng thái xác minh từ sổ trước lúc gọi. Với posted, số dư hiện tại đã gồm 100 vàng. Với unknown, tạm giữ yêu cầu và tra cứu trước khi kết luận. Khi đã đóng chỉ cho phép tra cứu một quyền đã xử lý. Dữ liệu sau dùng giờ UTC+7.

```csv
case_id,account,received_at,action,prior
C01,P01,2027-03-31 23:59:59,new,none
C02,P01,2027-04-01 00:00:00,new,none
C03,P01,2027-04-01 00:00:01,new,none
C04,P01,2027-04-30 23:59:59,new,none
C05,P01,2027-05-01 00:00:00,new,none
C06,P01,2027-05-01 00:00:01,new,none
C07,P01,2027-05-01 00:00:01,retry,posted
C08,P01,2027-05-01 00:00:01,retry,unknown
C09,P06,2027-04-30 23:59:59,new,none
```

Bài nối tiếp riêng cho P01 bắt đầu từ 50 vàng. Lúc 23:59:59 ngày 30/04, yêu cầu R1 tạo X05 và mất phản hồi. Lúc 00:00:01 ngày 01/05, P01 mở thiết bị khác và gửi R2 cho cùng M01, Q01. Lập phản hồi ticket, xác định bằng chứng cần lưu và kiểm tra hành vi nếu hệ thống tạm ngừng phát thưởng. Tách yêu cầu đang xác minh khỏi khoản đủ căn cứ bù.

## Kiểm tra giờ ngừng bán SHOP01

Dùng P01 trong môi trường test. Mỗi ca bắt đầu với số ngọc ở cột `opening_gems`, chưa mua gói, chưa có trang phục, điểm hay lượt nhận bậc 1. Đặt lại dữ liệu giữa các ca. Giờ nhận tại máy chủ là UTC+7. Với mỗi ca, thử mua mới đúng thời điểm trong bảng rồi ghi lại số ngọc, số trang phục đã giao và điểm vé.

```csv
case_id,account,opening_gems,received_at,order_id
S19,P01,19,2027-04-30 21:59:59,ORD19
S20,P01,20,2027-04-30 21:59:59,ORD20
S22,P01,20,2027-04-30 22:00:00,ORD22
S23,P01,20,2027-04-30 22:00:01,ORD23
```

Trong S20, giả lập mất phản hồi sau khi ghi nhận giao dịch. Gửi lại ORD20 lúc 22:00:01 để tra cứu kết quả cũ. Nhận phần thưởng bậc 1 lúc 22:01 rồi nhấn lại lúc 22:02. Điểm dùng để xác định bậc, không bị trừ khi nhận thưởng. So sánh trạng thái trước và sau 00:00 ngày 01/05. Trong S22, thử thêm yêu cầu Q01 lần đầu lúc 22:00:01 với số dư đầu 50 vàng.

## Kết quả tự kiểm tra

- Nhóm mục tiêu gồm P01, P02 và P06. Trong mùa P01 thấy preview, P02 và P06 thấy open, P03 và P04 giữ off. P05 không bị thay đổi. Tắt PREVIEW thì P01 thấy open sau khi tải lại. Tắt cả hai trả nhóm thử về off.
- Có một lần chạy đóng mùa hoàn tất muộn 6 phút. Không chạy thêm khi thấy S2 hoặc khi đã có CLOSE-1. Việc đóng quyền nhận mới vẫn phải tuân thủ mốc 17:00 UTC.
- C02, C03 và C04 đủ điều kiện cấp mới. C01 quá sớm, C05 và C06 hết hạn. C07 chỉ trả kết quả cũ. C08 cần xác minh. C09 chưa hoàn thành Q01. Trong bài nối tiếp, R1 và R2 cùng trỏ X05, số dư cuối 150 vàng, không bù thêm.
- S19 thiếu 1 ngọc, giữ 19 ngọc. S22 và S23 đã hết giờ bán, giữ 20 ngọc. Cả ba ca không giao trang phục hay điểm. Trong S22, Q01 vẫn mở nên số vàng tăng từ 50 lên 150.
- S20 mua thành công, còn 0 ngọc, có một trang phục và 30 điểm. Tra cứu ORD20 sau giờ bán trả kết quả cũ, không trừ hay giao thêm. Hai lần nhấn nhận bậc 1 chỉ tạo một khoản cộng 5 ngọc. Ngay trước khi đóng mùa có 5 ngọc, một trang phục và 30 điểm. Khi mùa đóng, điểm hết hiệu lực, 5 ngọc và trang phục vẫn còn.
- Hồ sơ đóng mùa cần đối chiếu lượt bán SHOP01 với trang phục và điểm đã giao, bậc đã nhận, tác vụ lịch, trạng thái cấu hình sau làm mới, ticket còn mở và người nhận bàn giao. Tắt cấu hình không xóa bút toán đã ghi.
