---
chapters:
  - "Dữ liệu thực hành"
  - "Nghiệm thu liên thông"
---

# Gộp hồ sơ, sửa kết quả và chia viện phí

## Dữ liệu và quy tắc giả lập

Toàn bộ mã và số liệu là giả lập. NB01 và NB02 có cùng mã định danh đã xác thực nhưng khác số điện thoại. NB03 trùng tên và dùng số liên hệ chung, mã định danh khác. Hai yêu cầu tranh lịch LH7 lúc 09:00, phòng P1 chỉ có một suất. Một lịch đã xác nhận chỉ tạo một lượt LK7. NB02 đang có công nợ 100.000 đồng của lượt cũ, theo dõi tách biệt.

LK7 có DV1 giá 600.000 đã thực hiện, DV2 giá 300.000 hủy trước thực hiện. Đã thu người bệnh 900.000. Sau khi trả lại tiền DV2, đề nghị bảo hiểm 400.000 cho DV1, chấp nhận 350.000. Bảo lãnh thanh toán thêm 100.000, không trùng quyền lợi. Hoàn phần dư sau khi hai bên trả tiền. Kết quả K1 của DV1 đã gửi, bản K2 đính chính phải được duyệt và thông báo lại. Tiếp đón không được sửa kết quả.

**Ca thuốc độc lập với LK7.** Phiếu TH8 yêu cầu 5 đơn vị thuốc M8 giá 40.000 đồng mỗi đơn vị. Người bệnh tự trả toàn bộ, không có bảo lãnh. Kho cấp 2 theo phiếu CP1 rồi 1 theo CP2, quầy đã tính và thu đủ tiền 3 đơn vị này. Hai đơn vị chưa cấp được hủy và chưa tính tiền. Kho nhận lại 1 đơn vị đủ điều kiện nhập kho theo phiếu RT8. Hoàn đúng đơn giá đã thu sau xác nhận nhập lại. RT8 được gửi lại cùng mã. Đối chiếu số lượng đã giao, đã trả, chưa cấp, số tiền thực thu và số chứng từ điều chỉnh.

## Các nhánh kiểm tra liên thông

- **Định danh và đặt lịch.** NB01 giữ liên kết với kết quả K1 của LK7. NB02 có lượt cũ LK2, kết quả K0 và công nợ 100.000. Mã giấy tờ cũ GT0 và mới GT1 đã được xác nhận thuộc cùng người. Giữ nguyên mã hồ sơ nguồn của mỗi phát sinh. Thử tách lại sau khi gộp nhầm. Lịch LH7 cần đồng thời phòng P1, nhân sự NS1 và máy M1. Yêu cầu YC1 được xác nhận trước, một kênh khác gửi lại YC1, rồi YC2 xin cùng máy ở phòng khác đúng giờ đó.
- **Kết quả và phân quyền.** DV1 gồm hai phần A và B. A có kết quả sơ bộ, B chưa làm. Sau đó cả hai hoàn tất, K1 được duyệt và gửi. Khi mất kết nối, hệ thống nhận thông báo số 3 về K2 hai lần trước thông báo số 2 xác nhận K1 đã gửi. Đã có thông báo số 1 tạo K1. Đợi đủ thứ tự trước khi phát thông báo đính chính. Người lập chỉ sửa bản nháp, người duyệt phải độc lập. Tiếp đón chỉ xem trạng thái, xuất toàn hồ sơ cần quyền riêng.
- **Thu theo đợt.** Trong LK7, bảo hiểm trả 200.000 ở đợt đầu và 150.000 ở đợt sau, bảo lãnh trả 100.000 ngay sau đợt sau. Giữ nguyên nguyên tắc hoàn phần dư khi đã nhận đủ. Ở ca giảm phí độc lập, dịch vụ DV3 giá 200.000, giảm 10% trước khi thu, hủy toàn bộ trước thực hiện. Xác định số hoàn theo chứng từ thu.

## Kết quả tự đối chiếu

Chỉ gộp NB01 và NB02 sau xác minh và phê duyệt, giữ mã cũ cùng liên kết lượt và công nợ để có thể tách lại. Không tự gộp NB03. Một suất chỉ xác nhận một lần. Giữ K1, lý do, người duyệt K2 và bằng chứng đã thông báo. Hoàn 300.000 rồi 450.000, người bệnh chịu 150.000, các bên chịu tổng 600.000. Không trừ công nợ lượt cũ vào số hoàn.

**TH8.** Kho giảm ròng 3 − 1 = 2 đơn vị. Thu ban đầu 120.000 đồng, lập một điều chỉnh giảm và hoàn 40.000 đồng theo RT8, thu ròng 80.000 đồng. Hai đơn vị chưa cấp không tạo khoản hoàn. Gửi lại RT8 không tăng tồn hoặc hoàn tiền thêm. Không cộng khoản này vào LK7.

- Khi tách lại, LK7 và K1 về NB01, LK2, K0 và nợ cũ về NB02. Không nhân bản kết quả hoặc công nợ. YC1 lặp trả cùng lịch, YC2 bị từ chối vì M1 đã được đặt dù khác phòng.
- A mới sơ bộ và B chưa làm thì DV1 chưa hoàn tất. Bù thông báo số 2, giữ cả K1 và K2, chỉ thông báo đính chính một lần sau duyệt. Từ chối tự duyệt, sửa bản đã trả và xuất hồ sơ khi thiếu quyền.
- Sau 200.000 đầu tiên vẫn chờ 150.000 bảo hiểm và 100.000 bảo lãnh. Không hoàn 450.000 hai lần. Ca DV3 thu 180.000 và hoàn đúng 180.000, không hoàn phần đã giảm.
