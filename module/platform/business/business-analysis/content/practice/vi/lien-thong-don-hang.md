---
chapters:
  - "Bản đồ hệ thống doanh nghiệp"
---

# Một đơn hàng qua năm hệ thống

## Đề bài giả lập

Cửa hàng bán hai bộ hàng X, mỗi bộ 450.000 đồng. Bỏ qua phí, thuế và chiết khấu. Mọi thời điểm cùng ngày theo giờ Việt Nam. Hệ thống bán hàng xác định nghĩa vụ với khách. CRM quản lý khách và cơ hội. Kho quản lý tồn khả dụng. Cổng thanh toán xác nhận thu, hoàn. ERP quản lý chứng từ và công nợ.

| Giờ | Hệ thống và mã | Dữ kiện |
|---|---|---|
| 08:55 | CRM, KH8 và CH42 | Cơ hội của khách KH8 được chấp nhận. |
| 09:00 | Bán hàng, đơn DH42, dòng L1 | Tạo một đơn từ CH42, số lượng 2, hạn giữ đến 09:15. |
| 09:01 | Kho, GH42 | Đầu ngày có 3 bộ đạt. Giữ 2 bộ cho DH42. |
| 09:05 | Cổng, GD42, sự kiện E7 | Thu đủ 900.000 đồng. E7 được gửi lại lúc 09:06. |
| 10:00 | Kho, PX42 | Xuất 2 bộ cho L1. Khách xác nhận đã nhận đủ lúc 11:00. |
| 11:02 | ERP, HD42 và PT42 | Ghi nhận 900.000 phải thu và đối trừ số tiền đã thu. |
| 15:00 | Bán hàng, TR42 | Khách trả một bộ. Kho tiếp nhận NK42, kiểm đạt rồi nhập lại. |
| 15:30 | ERP, DC42 và cổng, HT42 | Giảm nghĩa vụ khách 450.000 đồng và hoàn đủ. |

Dựng bản đồ năng lực, sơ đồ tuần tự, bảng nối mã và trạng thái từng hệ thống ở 09:06, 11:02, 15:30. Mỗi yêu cầu hoàn phải có người duyệt khác người đề nghị. Nhân viên kho xác nhận thực nhận, kế toán đối soát độc lập. Người bán không có quyền tự ghi giao dịch cổng.

## Nhánh độc lập

Lặp lại từ 09:01. Không có E7 trước hạn. Lúc 09:15 kho giải phóng quyền giữ, lúc 09:16 bán hết hàng cho người khác. Đến 09:18 mới nhận được kết quả thu 900.000. Chính sách không cho bán âm, không chờ bổ sung hàng. Ghi rõ ai xác minh giao dịch và cách thông báo cho khách.

## Tự đối chiếu

```mermaid
flowchart LR
    CRM["CRM · KH8 / CH42"] -->|Chuyển cơ hội| DH["Bán hàng · DH42 / L1"]
    DH -->|Giữ và xuất| K["Kho · GH42 / PX42"]
    K -->|Xác nhận đã nhận lại NK42| DH
    DH -->|Thu và hoàn đã duyệt| TT["Cổng · GD42 / HT42"]
    TT -->|Sự kiện thu và hoàn| DH
    DH -->|Đơn và trả hàng TR42| ERP["ERP · HD42 / PT42 / DC42"]
    TT -->|Bảng kê| ERP
    K -->|Số thực xuất và thực nhập| ERP
```

| Vai trò | Được làm | Phải từ chối | Bằng chứng |
|---|---|---|---|
| Bán hàng | Đề nghị TR42 trong cửa hàng phụ trách | Duyệt chính đề nghị của mình | Người tạo và mã dòng L1 |
| Kho | Xác nhận NK42 tại kho được giao | Sửa giá hoàn hoặc tự tạo HT42 | Phiếu kiểm hàng và số lượng đạt |
| Quản lý | Duyệt đúng phạm vi ủy quyền còn hạn | Duyệt khi ủy quyền đã hết hoặc khi là người đề nghị | Phiên bản ủy quyền và giờ duyệt |
| Kế toán | Đối soát và xuất bảng kê trong đơn vị được phân quyền | Chỉnh giao dịch nguồn hoặc xuất đơn vị khác | Số chứng từ, bộ lọc và lịch sử xuất |

- 09:06 có 3 bộ vật lý, 2 đang giữ, 1 khả dụng, một khoản thu. 11:02 còn 1 bộ, không còn giữ, số phải thu sau đối trừ bằng 0. 15:30 tồn đạt là 2, một bộ bán ròng, tiền thu ròng 450.000 và công nợ bằng 0. Hai lần nhận E7 không sinh thêm phiếu thu.
- Với nhánh đến muộn, giữ nguyên bằng chứng đã thu, không xuất hàng. Đề nghị hoàn đủ với mã riêng và theo dõi tới xác nhận cuối. Chỉ kết luận tiền ròng bằng 0 sau khi xác nhận hoàn.
- Khi CRM báo đã hoàn nhưng cổng còn chờ, người hỗ trợ tra HT42 tại cổng, kế toán giữ dòng chờ đối soát, không phát sinh lệnh thứ hai. Nộp nhật ký quyết định và ma trận quyền theo hành động, phạm vi dữ liệu và bằng chứng.
