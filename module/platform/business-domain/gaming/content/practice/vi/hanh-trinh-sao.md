---
chapters:
  - "Thực hành Hành Trình Sao"
  - "Đối soát sự cố mùa M01"
---

# Mùa M01 của Hành Trình Sao

## Dữ liệu và quy tắc giả lập

Máy chủ Sông, mùa M01 từ 00:00 ngày 01/04 tới trước 00:00 ngày 01/05/2027, UTC+7. P01 có 50 vàng, 20 ngọc, 2 vé. Trận T01 tiêu 1 vé và hoàn thành Q01 thưởng 100 vàng một lần mỗi tài khoản trong mùa. Ghi thưởng thành công nhưng mất phản hồi, người chơi bấm lại. Hai yêu cầu mua khác mã, mỗi món giá 100 vàng, không cho vay, mua trọn món.

P02 có 1 ô trống, nhận gói 3 vật phẩm không xếp chồng. Chính sách chuyển nguyên gói vào hộp thư chờ đủ chỗ, không cấp một phần. P01 đứng đầu với 1.500 điểm. P02 và P03 cùng 1.200 điểm vào 19:10 và 19:15 ngày 30/04. Ai đạt trước đứng trên, nếu bằng thời gian thì dùng số thứ tự xác nhận nhỏ hơn. Thưởng riêng hạng hai 50 ngọc. P02 ban đầu có 0 ngọc, dùng hết thưởng để nâng cấp rồi trận cộng 100 điểm bị hủy. Không cho số dư âm. Ghi khoản phải thu hồi, bù từ ngọc thưởng tương lai theo quy tắc của mùa.

## Hai đầu ra cho tình huống mua đồng thời

Trong chương Thực hành Hành Trình Sao, lập bảng quy tắc trước khi chạy thử. Từ 150 vàng, hai yêu cầu BUY01 và BUY02 độc lập, mỗi yêu cầu mua một món giá 100. Chỉ một yêu cầu được chấp nhận. Không giả định mã nhỏ hơn luôn thắng. Kiểm tra lại cả hai thứ tự xử lý và tình huống gửi lại đúng mã đã thành công.

Trong chương Đối soát sự cố mùa M01, dùng nhật ký giả lập sau. Đếm số khoản trừ và số vật phẩm giao theo mã giao dịch, giải thích cho P01 vì sao có nhiều phản hồi nhưng chỉ một lần mua thành công. Nộp biên bản có số dư đầu, cuối, bằng chứng giao hàng và quyết định có cần bồi hoàn hay không.

```csv
seq,request_id,outcome,tx_id,delivery_id,gold_after
1,BUY01,committed,X06,ITEM01,50
2,BUY02,insufficient_funds,,,50
3,BUY01,replayed,X06,ITEM01,50
```

X06 và ITEM01 mỗi mã xuất hiện hai lần trong phản hồi nhưng chỉ có một cặp giao dịch và giao hàng. Không bù thêm. Nếu thiếu bằng chứng ITEM01, chuyển xác minh giao hàng trước khi quyết định xử lý.

## Kết quả tự đối chiếu

P01 còn 1 vé, sau khi nhận lại Q01 vẫn có 150 vàng và 20 ngọc. Chỉ một lần mua thành công, còn 50 vàng. P02 có một quyền nhận gói, không có ba vật phẩm rời được cấp thêm. Hạng hai ban đầu P02, sau điều chỉnh P02 còn 1.100 điểm, P03 lên hạng hai. Ghi khoản thu hồi P02 50 ngọc tách khỏi số dư chi tiêu và cấp P03 50 ngọc một lần. Đối chiếu theo phiên bản kết quả, không xóa giao dịch nâng cấp.
