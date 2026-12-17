---
lessons:
  - "Dựng lịch Microsoft Project với quan hệ phụ thuộc, lịch nghỉ và nguồn lực dùng chung"
  - "Lưu đường cơ sở trong Project desktop và đọc chênh lệch khi đổi ngày hoàn thành thực tế"
  - "Theo dõi hạn giao giữa các đội bằng Asana và kiểm tra tác động khi công việc trước bị trễ"
  - "Dùng Trello cho đợt nghiệm thu nhỏ và quy định bằng chứng cần có trước khi chuyển thẻ"
  - "Lập danh sách bàn giao trên ClickUp với người nhận, ngày hẹn và trạng thái chấp thuận"
  - "Đối chiếu chi phí thực tế với ngân sách từng gói việc bằng PivotTable trong Excel"
  - "Liên kết báo cáo tuần trên Confluence với truy vấn Jira và biên bản quyết định đúng phiên bản"
---

# Lịch tích hợp và sổ chi phí cho đợt giao Q01

Dùng dữ liệu giả lập sau trong bản làm việc riêng. Lịch này là biến thể có ngày nghỉ và người kiểm thử dùng chung. Không cộng các ngày dưới đây vào bài đường găng 20 ngày của M01.

## Microsoft Project và Asana

Ngày 1 là thứ Hai 01/03/2027. Làm từ thứ Hai đến thứ Sáu, 8 giờ mỗi ngày, nghỉ riêng thứ Tư 03/03. Mọi quan hệ là kết thúc rồi mới bắt đầu vào ngày làm việc kế tiếp. Đội Ứng dụng và Dịch vụ làm song song. Chỉ có một người QA, mỗi việc dùng toàn bộ ngày, ưu tiên QA-A khi cùng sẵn sàng. Mỗi việc không được chia nhỏ.

```csv
task,owner,duration_days,predecessors
APP,Application,2,
API,Service,2,
QA-A,QA,2,APP
QA-B,QA,1,API
UAT,Operations,1,QA-A|QA-B
```

Lưu lịch cơ sở đã cân bằng nguồn lực. Sau đó ghi nhận API hoàn thành thực tế cuối ngày 08/03. So sánh hạn UAT cũ và mới trên Microsoft Project. Trên Asana, biểu diễn phụ thuộc của UAT, cập nhật người nhận và lý do đổi hạn. Không đưa quan hệ ưu tiên dùng chung người QA vào danh sách phụ thuộc kỹ thuật nếu có thể phân bổ bằng lịch nguồn lực.

## PivotTable theo gói việc

Đơn vị triệu đồng. Bảng định mức có một dòng cho mỗi gói. Bảng chi có một dòng cho từng chứng từ đã duyệt. Chốt đến hết ngày 08/03. Không cộng lặp ngân sách sau khi nối với nhiều chứng từ cùng gói.

```csv
package,budget
APP,250
API,300
QA,200
UAT,150
```

```csv
document,package,posted_on,amount
CT01,APP,2027-03-01,80
CT02,API,2027-03-01,120
CT03,APP,2027-03-04,70
CT04,QA,2027-03-05,60
CT05,API,2027-03-08,100
CT06,QA,2027-03-08,20
CT07,UAT,2027-03-10,30
```

## Trello, ClickUp và Confluence

Gắn ca U01 kiểm tra P01 từ 50 lên 150 vàng với một bút toán X05. U02 gửi lại phải trả X05 và giữ 150 vàng. Hiện U01 có ảnh và sổ khớp, U02 chỉ có ảnh giao diện. Đặt điều kiện chuyển thẻ Trello sang đạt. Tạo nhiệm vụ ClickUp giao QA bổ sung sổ cho U02 trước UAT một ngày làm việc và đại diện vận hành xác nhận sau đó.

### Hồ sơ báo cáo tuần trên Confluence

Chốt báo cáo lúc 18:00 ngày 08/03/2027, UTC+7. BL1 là lịch cơ sở đã lưu sau khi cân bằng người QA, trước khi biết API giao trễ. Đối chiếu BL1 với biên bản BB2 và bản xuất Jira dưới đây. Có thể làm trên bảng tính khi chưa có tài khoản công cụ.

**Trích biên bản BB2, bản 1, ký lúc 17:15 ngày 08/03**

- Đại diện Dịch vụ xác nhận API hoàn tất lúc 17:00. Trưởng nhóm QA đồng ý bố trí người kiểm thử cho QA-B ngày 09/03. Project Manager duyệt cập nhật hạn tác nghiệp của QA-B trên Jira.
- Đại diện vận hành đề nghị chuyển UAT sang 10/03. Đề nghị CR-01 đang chờ nhà tài trợ duyệt. Chỉ nhà tài trợ được đổi mốc cam kết UAT. Project Manager phải báo lại trước 09:00 ngày 09/03. Giữ BL1 để đo độ trễ.

**Bản xuất bộ lọc Jira M01 lúc 18:00** dùng truy vấn `project = HTS AND fixVersion = "M01" ORDER BY key ASC`. Cột `task` nối với lịch, `due` là hạn đang ghi trên Jira, `finished` là ngày hoàn thành thực tế. Ô trống nghĩa là việc chưa xong. Bản xuất này độc lập với sáu việc J01–J06 trong bài dự báo tuần 8.

```csv
issue,fixVersion,task,status,due,finished,updated_at
HTS-101,M01,APP,Done,2027-03-02,2027-03-02,2027-03-02 17:05
HTS-102,M01,API,Done,2027-03-02,2027-03-08,2027-03-08 17:02
HTS-103,M01,QA-A,Done,2027-03-05,2027-03-05,2027-03-05 17:04
HTS-104,M01,QA-B,Ready,2027-03-09,,2027-03-08 17:24
HTS-105,M01,UAT,Blocked,2027-03-09,,2027-03-08 17:30
```

Soạn trang báo cáo ghi giờ chốt, phiên bản biên bản và truy vấn. Đính kèm bản xuất để người đọc có thể dựng lại báo cáo sau khi các việc thay đổi. Cho từng việc, ghi hạn BL1, hạn Jira, ngày hoàn thành thực tế hoặc dự báo, căn cứ và người có quyền duyệt. Nếu CR-01 được duyệt sáng hôm sau, ghi phụ lục có thời điểm, không sửa ngược báo cáo đã chốt.

## Mốc tự đối chiếu

- APP và API dự kiến xong 02/03. QA-A làm ngày 04 và 05/03. QA-B làm ngày 08/03. UAT dự kiến 09/03. Nếu bỏ qua nguồn lực chung sẽ xếp chồng hai việc QA ngày 04/03.
- Khi API xong 08/03, QA-B chuyển sang 09/03 và UAT sang 10/03, muộn một ngày làm việc. Hạn bổ sung sổ là 09/03. U02 chưa đủ bằng chứng nghiệm thu.
- Tại giờ chốt, 3/5 việc đã xong. HTS-102 trễ ba ngày làm việc so với BL1, gồm 04, 05 và 08/03. HTS-104 đã được duyệt đổi hạn tác nghiệp từ 08 sang 09/03. HTS-105 vẫn bị chặn, hạn cam kết và hạn Jira cùng là 09/03. Ngày 10/03 chỉ là dự báo cho đến khi CR-01 được duyệt. Không ghi UAT đã được dời chính thức trong báo cáo ngày 08/03.
- Chi đã ghi nhận của APP, API, QA, UAT lần lượt là 150, 220, 80 và 0. Tổng 450 trên 900. Giữ UAT dù chưa có chi phí trong kỳ. CT07 nằm ngoài kỳ. Đối chiếu chênh lệch từng gói rồi kiểm tra tổng phần ngân sách chưa chi là 450.
