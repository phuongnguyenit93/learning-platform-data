# Lập bảng liên kết mã cơ hội, đơn hàng, phiếu xuất, giao dịch và chứng từ kế toán

## Mục tiêu

Trong bản đồ hệ thống doanh nghiệp, một đơn hàng không có một mã duy nhất được mọi hệ thống dùng chung. CRM có mã cơ hội, bán hàng có mã đơn và dòng hàng, kho có mã giữ/xuất/nhập, cổng thanh toán có mã giao dịch, ERP có mã chứng từ. Bảng liên kết mã giúp BA trả lời: **đối tượng này liên quan đến đối tượng nào, theo nghiệp vụ gì, với bằng chứng nào và do hệ thống nào xác nhận?**

Sau bài này, bạn có thể:

- Chọn đúng đơn vị của một dòng liên kết, không ép quan hệ một–nhiều thành một–một.
- Phân biệt mã giao dịch, mã sự kiện và mã chứng từ kế toán.
- Lập bảng nối mã để truy vết từ cơ hội đến đơn, xuất hàng, thu tiền và trả/hoàn.
- Phát hiện liên kết thiếu, liên kết mơ hồ và phép nối gây cộng trùng số lượng hoặc tiền.
- Viết yêu cầu và tiêu chí nghiệm thu cho việc đối soát liên hệ giữa các hệ thống.

Đây là tài liệu thực hành trong phạm vi BUSINESS_ANALYSIS. Mục tiêu là đặc tả quan hệ nghiệp vụ và bằng chứng để triển khai, kiểm thử, nghiệm thu; không yêu cầu chọn sản phẩm tích hợp hoặc thiết kế toàn bộ nền tảng dữ liệu.

## 1. Bảng liên kết mã không phải một bảng tổng hợp doanh thu

Một bảng dạng `cơ_hội | đơn | phiếu_xuất | giao_dịch | hóa_đơn` dễ đọc khi mỗi đối tượng chỉ có một bản ghi. Nó nhanh chóng sai khi một đơn có hai phiếu xuất, hai lần thu hoặc nhiều lần hoàn. Nếu nối tất cả các bảng chi tiết cùng lúc, một khoản thu có thể xuất hiện trên nhiều dòng rồi bị cộng nhiều lần.

Nên phân biệt ba sản phẩm:

| Sản phẩm | Mỗi dòng biểu diễn | Dùng để làm gì |
|---|---|---|
| Danh mục mã/đối tượng | Một đối tượng tại một hệ thống | Hiểu mã đại diện cho điều gì và ai sở hữu dữ liệu |
| Bảng liên kết | Một quan hệ có ý nghĩa giữa hai đối tượng | Truy vết, kiểm tra chứng cứ và tìm liên kết thiếu |
| Báo cáo đối soát | Một đơn hàng, một giao dịch hoặc một kỳ, theo đơn vị đã công bố | So sánh số lượng, tiền, trạng thái sau khi khử trùng và tổng hợp đúng cấp |

**Không cộng cột tiền trong bảng liên kết để tính doanh thu.** Cùng khoản 900.000 đồng có thể được nhắc ở liên kết thu tiền, sự kiện báo thu và đối trừ kế toán. Đó là ba dấu vết của cùng một nghiệp vụ, không phải ba khoản thu.

### Nguồn có thẩm quyền theo từng loại dữ liệu

| Hệ thống | Xác nhận dữ liệu gì trong tình huống này? | Không được dùng thay cho |
|---|---|---|
| CRM | Khách hàng, cơ hội và liên hệ chuyển đổi cơ hội | Xác nhận thu/hoàn của cổng |
| Bán hàng | Đơn, dòng hàng, nghĩa vụ với khách, yêu cầu trả hàng | Giao dịch tiền do người bán tự ghi |
| Kho | Giữ hàng, thực xuất, thực nhập và kết quả kiểm đạt | Số tiền được phép hoàn |
| Cổng thanh toán | Kết quả thu và hoàn thực tế | Chứng từ hạch toán của ERP |
| ERP | Chứng từ, đối trừ và công nợ | Xác nhận tồn khả dụng của kho |

Một trạng thái sao chép từ hệ thống khác phải giữ được đường dẫn về nguồn có thẩm quyền. CRM ghi “đã hoàn” không đủ để kết luận tiền đã hoàn nếu cổng vẫn báo chờ.

## 2. Dữ liệu giả lập: một đơn đi qua năm hệ thống

Cửa hàng bán hai bộ hàng X, mỗi bộ 450.000 đồng; tổng đơn 900.000 đồng. Bỏ qua phí, thuế và chiết khấu. Các mốc giờ cùng ngày theo giờ Việt Nam. Dữ liệu dưới đây chỉ dùng cho bài liên kết mã này.

| Thời điểm | Dữ kiện nguồn |
|---|---|
| 08:55 | CRM chấp nhận cơ hội CH42 của khách KH8. |
| 09:00 | Bán hàng tạo DH42 từ CH42, có dòng L1 số lượng 2, hạn giữ 09:15. |
| 09:01 | Kho có 3 bộ đạt đầu ngày; GH42 giữ 2 bộ cho DH42. |
| 09:05 | Cổng xác nhận GD42 thu 900.000 đồng qua sự kiện E7. |
| 09:06 | Cổng gửi lại E7, không có khoản thu mới. |
| 10:00 | Kho xuất 2 bộ cho L1 bằng PX42. Khách xác nhận nhận đủ lúc 11:00. |
| 11:02 | ERP lập HD42 ghi nhận phải thu 900.000 đồng và PT42 đối trừ số đã thu. |
| 15:00 | Bán hàng ghi TR42 trả một bộ; kho tiếp nhận NK42, kiểm đạt rồi nhập lại. |
| 15:30 | ERP ghi DC42 giảm nghĩa vụ khách 450.000 đồng; cổng xác nhận HT42 hoàn đủ 450.000 đồng. |

Mỗi yêu cầu hoàn phải có người duyệt khác người đề nghị. Kho xác nhận thực nhận, kế toán đối soát độc lập; người bán không được tự ghi giao dịch cổng. Các yêu cầu hoàn 300.000 và 200.000 đồng thuộc bài thực hành khác, **không cộng vào DH42**.

### Nhánh độc lập: thu đến sau khi hết hàng

Lặp lại từ 09:01, không dùng kết quả của luồng chính. Không có E7 trước hạn. Lúc 09:15 kho giải phóng quyền giữ; 09:16 hàng được bán hết cho người khác; 09:18 mới nhận kết quả thu 900.000 đồng. Chính sách không cho bán âm và không chờ bổ sung hàng.

Trong nhánh này, bảng liên kết phải giữ được bằng chứng đã thu nhưng không được suy ra có phiếu xuất. Cần có yêu cầu hoàn toàn bộ với mã riêng và theo dõi đến xác nhận cuối. Đề không cung cấp mã yêu cầu hoàn/giao dịch hoàn của nhánh này; hãy ghi thiếu dữ liệu cần bổ sung, không lấy TR42, DC42 hoặc HT42 của luồng chính để lấp chỗ trống.

## 3. Chọn khóa và ý nghĩa quan hệ trước khi điền mã

### 3.1. Mã nhìn giống nhau chưa chắc là cùng một đối tượng

Khóa tham chiếu nên đủ để định danh duy nhất trong phạm vi triển khai:

`đơn_vị + hệ_thống + loại_đối_tượng + mã_nguồn`

Với dòng hàng, thường cần thêm mã đơn cha vì `L1` có thể chỉ duy nhất trong một đơn. Trong bài, nên viết `Bán hàng / dòng đơn / DH42:L1`, thay vì chỉ `L1`.

Ở môi trường nhiều tài khoản cổng hoặc nhiều kho, BA còn phải xác định mã có duy nhất xuyên tài khoản, kho, chi nhánh hay không. Chỉ bổ sung chiều khóa khi phạm vi duy nhất thực tế đòi hỏi; không mặc định tất cả các hệ thống dùng chung một không gian mã.

Ba câu hỏi phải chốt với chủ dữ liệu:

1. Mã này duy nhất ở đâu và có được tái sử dụng sau khi hủy không?
2. Khi tách/gộp/sửa nghiệp vụ, tạo mã mới hay giữ mã và tăng phiên bản?
3. Mã tham chiếu ngoài được ghi vào trường nào, do ai và lúc nào ghi?

Không nối tự động bằng tên khách, số tiền và giờ gần nhau. Hai giao dịch cùng 900.000 đồng có thể thuộc hai đơn khác nhau. Các thuộc tính này dùng để phát hiện ứng viên cần xác minh, không thay được bằng chứng liên kết.

### 3.2. Phân biệt ba loại mã dễ nhầm

- **GD42** là giao dịch thu 900.000 đồng tại cổng.
- **E7** là sự kiện thông báo về GD42. Hai lần nhận E7 là hai lần giao cùng một sự kiện, không phải hai giao dịch thu.
- **PT42** là chứng từ ERP ghi nhận/đối trừ tiền đã thu. PT42 không phải một lần thu thêm ở cổng.

Tương tự, **HT42** là giao dịch hoàn ở cổng, còn **DC42** là chứng từ điều chỉnh nghĩa vụ trong ERP. Không đổi tên hai mã này thành một “mã hoàn chung” rồi làm mất xuất xứ.

### 3.3. Quan hệ phải có động từ và cấp dữ liệu

| Quan hệ | Cấp nối nên ghi | Khả năng phát sinh trong thực tế |
|---|---|---|
| Cơ hội được chuyển thành đơn | Cơ hội → đơn | Một cơ hội có thể tạo nhiều đơn nếu nghiệp vụ cho phép |
| Đơn bao gồm dòng | Đơn → dòng đơn | Một–nhiều |
| Giữ hàng/phân bổ cho dòng | Phiếu giữ → dòng đơn | Có thể nhiều phiếu hoặc nhiều dòng; cần số lượng phân bổ |
| Xuất hàng cho dòng | Phiếu xuất → dòng đơn | Có thể xuất nhiều đợt hoặc một phiếu chứa nhiều dòng |
| Thu tiền cho đơn | Giao dịch thu → đơn | Có thể một–nhiều hoặc nhiều–nhiều khi thu gộp, phải có số tiền phân bổ |
| Chứng từ đối trừ khoản thu | Chứng từ ERP → giao dịch thu và nghĩa vụ được đối trừ | Không giả định mã hai hệ thống giống nhau |
| Trả hàng theo dòng | Yêu cầu trả → dòng đơn | Có thể trả từng phần, nhiều lần |
| Hoàn dựa trên yêu cầu đã duyệt | Giao dịch hoàn → yêu cầu hoàn/trả và giao dịch thu gốc | Có thể nhiều lần hoàn, không vượt phần được phép |

Các khả năng trên là điều cần khảo sát, không phải khẳng định mọi doanh nghiệp đều có chúng. Với DH42, chỉ điền các đối tượng và phân bổ được dữ kiện xác nhận.

## 4. Cấu trúc tối thiểu của một dòng liên kết

Một dòng chỉ biểu diễn **một quan hệ**. Liên kết đến ba đối tượng thì ghi ba dòng có loại quan hệ rõ ràng, thay vì nhét danh sách mã vào một ô.

| Trường | Ý nghĩa và quy tắc |
|---|---|
| `link_id` | Mã kỹ thuật của dòng liên kết, không thay mã nghiệp vụ nguồn |
| `source_ref`, `target_ref` | Hai khóa có đủ hệ thống, loại đối tượng, mã và phạm vi duy nhất |
| `relation_type` | Loại quan hệ đã thống nhất, chẳng hạn `payment_for_order` hoặc `issue_for_line` |
| `allocated_qty`, `qty_unit` | Số lượng phân bổ nếu quan hệ liên quan hàng hóa; không dùng thay số lượng tồn |
| `allocated_amount`, `currency` | Tiền phân bổ nếu quan hệ liên quan nghĩa vụ/tiền; không tự suy đơn vị tiền |
| `business_at` | Thời điểm nghiệp vụ có hiệu lực theo nguồn |
| `observed_at` | Thời điểm bảng liên kết nhận/ghi nhận được thông tin |
| `source_event_ref` | Mã sự kiện gây cập nhật, nếu có; khác khóa của giao dịch |
| `evidence_ref` | Tham chiếu bản ghi nguồn, chứng từ hoặc nhật ký xác minh |
| `verification_status` | Đã xác minh, chờ bằng chứng hoặc mâu thuẫn; đây là trạng thái của liên kết |
| `verified_by`, `verified_at` | Người/vai trò và lúc xác minh; có thể là quy tắc tự động đã được phê duyệt |

Không có số lượng hoặc tiền phù hợp thì để trống, không ghi 0 chỉ để đủ ô. Số 0 là một giá trị nghiệp vụ; trống nghĩa là không áp dụng hoặc chưa có dữ liệu và phải được phân biệt rõ.

**Trạng thái liên kết khác trạng thái nghiệp vụ.** “Đã xác minh DH42 liên quan GD42” không tự đồng nghĩa “GD42 đã thành công”. Cần đọc kết quả giao dịch từ cổng. Khi E7 gửi lại, cập nhật dấu vết nhận sự kiện, không tạo thêm giao dịch hoặc thêm một liên kết thu mới giống hệt.

### Ràng buộc chất lượng dữ liệu

- Tham chiếu phải tồn tại tại nguồn hoặc được đánh dấu chờ đồng bộ, không biến thành mã rỗng được coi là hợp lệ.
- Một quan hệ giống hệt giữa cùng hai đối tượng, cùng phần phân bổ không được tạo mới chỉ vì nhận lại thông điệp.
- Mã sự kiện cần duy nhất trong phạm vi nguồn/tài khoản đã thỏa thuận; không mặc định `E7` duy nhất trên mọi cổng.
- Quan hệ nhiều–nhiều phải có cấp phân bổ rõ. Nếu một dòng có thể được tách thành nhiều phân bổ, cần mã phân bổ nguồn làm khóa chống trùng.
- Tiền thu/hoàn phải là số nguyên dương theo đơn vị đồng trong bài này; không dùng số âm để mã hóa một giao dịch hoàn. Loại nghiệp vụ quyết định chiều tiền khi tổng hợp.
- Không suy mã dòng hóa đơn ERP từ mã dòng L1. Đề chỉ cho HD42 ở cấp đơn, chưa cho mã dòng chứng từ ERP.
- Nếu sửa liên kết sai, giữ lịch sử giá trị cũ, lý do, người sửa và bằng chứng; không sửa/xóa giao dịch gốc để làm cho bảng trông khớp.

## 5. Bài thực hành

Dùng dữ kiện ở mục 2, tự làm trước khi mở phần đối chiếu.

1. Lập danh mục mã, gồm hệ thống, loại đối tượng và phạm vi định danh.
2. Lập các dòng nối từ CH42 đến DH42, L1, GH42, PX42, GD42, HD42, PT42 và nhánh trả/hoàn TR42, NK42, DC42, HT42. Mỗi dòng có loại quan hệ, số lượng/tiền nếu áp dụng và căn cứ xác minh.
3. Ghi những liên kết đã có tại 09:06, 11:02 và 15:30. Phân biệt “chưa phát sinh theo dòng thời gian” với “đáng lẽ đã có nhưng chưa nhận được”.
4. Chứng minh nhận E7 hai lần không tạo hai khoản thu hoặc hai PT42.
5. Với nhánh đến muộn, chỉ ra mã/liên kết không được lấy từ luồng chính; ghi chủ thể xác minh khoản thu và người chịu trách nhiệm thông báo cho khách.

Sản phẩm nộp gồm một bảng liên kết, một bảng ảnh chụp theo thời điểm và danh sách liên kết thiếu/mâu thuẫn cần xử lý. Không cần vẽ lại toàn bộ bản đồ năng lực hoặc đặc tả API.

## 6. Tự đối chiếu: bảng mã và liên kết của luồng chính

### 6.1. Danh mục mã

| Hệ thống | Mã | Đại diện cho |
|---|---|---|
| CRM | KH8; CH42 | Khách hàng; cơ hội được chấp nhận |
| Bán hàng | DH42; DH42:L1; TR42 | Đơn; dòng bán 2 bộ; trả 1 bộ |
| Kho | GH42; PX42; NK42 | Giữ 2 bộ; xuất 2 bộ; nhận lại 1 bộ kiểm đạt |
| Cổng | GD42; HT42 | Thu 900.000 đồng; hoàn 450.000 đồng |
| Cổng | E7 | Sự kiện thu của GD42, được giao hai lần |
| ERP | HD42; PT42; DC42 | Phải thu 900.000 đồng; đối trừ tiền đã thu; giảm nghĩa vụ 450.000 đồng |

Không có mã riêng cho xác nhận khách nhận hàng trong đề. Có thể lưu bằng chứng nhận đủ lúc 11:00 tham chiếu DH42/PX42, nhưng không tự đặt thêm mã chứng từ nguồn rồi coi là có thật.

### 6.2. Các quan hệ cần truy được

Bảng dưới dùng tên hệ thống và mã đã định nghĩa để viết gọn. Khi triển khai phải lưu đủ khóa và thông tin xác minh ở mục 4. Cột “căn cứ” là dữ kiện nguồn cần đối chiếu, không phải tên tệp hoặc URL có thật.

| Đầu liên kết | Quan hệ | Cuối liên kết | Phân bổ | Căn cứ |
|---|---|---|---|---|
| CRM KH8 | Có cơ hội | CRM CH42 | Không áp dụng | Cơ hội của KH8 được chấp nhận lúc 08:55 |
| CRM CH42 | Chuyển thành | Bán hàng DH42 | Không áp dụng | DH42 được tạo từ CH42 lúc 09:00 |
| Bán hàng DH42 | Bao gồm | Bán hàng DH42:L1 | 2 bộ | Dòng đơn L1 |
| Kho GH42 | Giữ cho | Bán hàng DH42:L1 | 2 bộ | GH42 giữ 2 bộ cho đơn chỉ có dòng L1 |
| Cổng GD42 | Thu cho | Bán hàng DH42 | 900.000 VND | Kết quả thu của cổng lúc 09:05 và tham chiếu đơn |
| Cổng E7 | Thông báo kết quả | Cổng GD42 | Không cộng tiền | Hai lần nhận cùng E7 lúc 09:05 và 09:06 |
| Kho PX42 | Xuất cho | Bán hàng DH42:L1 | 2 bộ | Phiếu xuất lúc 10:00 |
| ERP HD42 | Ghi nghĩa vụ của | Bán hàng DH42 | 900.000 VND | Chứng từ ERP lúc 11:02 |
| ERP PT42 | Ghi nhận khoản thu | Cổng GD42 | 900.000 VND | Dấu vết đối trừ khoản đã thu |
| ERP PT42 | Đối trừ nghĩa vụ trên | ERP HD42 | 900.000 VND | Liên hệ đối trừ trong ERP |
| Bán hàng TR42 | Trả theo | Bán hàng DH42:L1 | 1 bộ | Yêu cầu trả lúc 15:00 |
| Kho NK42 | Tiếp nhận theo | Bán hàng TR42 | 1 bộ đạt | Phiếu nhận lại và kiểm đạt |
| ERP DC42 | Điều chỉnh cho | Bán hàng TR42 | 450.000 VND | Chứng từ giảm nghĩa vụ lúc 15:30 |
| ERP DC42 | Điều chỉnh nghĩa vụ trên | ERP HD42 | 450.000 VND | Liên hệ chứng từ điều chỉnh với chứng từ gốc |
| Cổng HT42 | Hoàn theo | Bán hàng TR42 | 450.000 VND | Yêu cầu đã duyệt và kết quả hoàn cuối |
| Cổng HT42 | Hoàn từ khoản thu | Cổng GD42 | 450.000 VND | Tham chiếu giao dịch thu gốc của hoàn |

Một số quan hệ trong bảng là **liên hệ nghiệp vụ cần có**, không đồng nghĩa đề đã cung cấp tên trường khóa ngoại ở từng phần mềm. Khi chuyển sang đặc tả triển khai, BA phải xác định trường tham chiếu hoặc bước xác minh độc lập cho PT42–GD42, DC42–HD42 và HT42–GD42. Không điền trạng thái “đã xác minh bằng dữ liệu nguồn” nếu mới suy luận từ số tiền trùng nhau.

GH42 được gắn với L1 vì bài chỉ có một dòng. Nếu đơn có nhiều dòng, dữ kiện “giữ 2 bộ cho DH42” chưa đủ để phân bổ cho từng dòng; phải lấy chi tiết giữ hàng. Tương tự, không dùng quan hệ HD42–DH42 để tự tạo mã dòng hóa đơn.

### 6.3. Đường truy vết tối thiểu

```mermaid
flowchart LR
    CH["CRM: CH42"] -->|chuyển thành| DH["Bán hàng: DH42 / L1"]
    GH["Kho: GH42"] -->|giữ 2 bộ| DH
    PX["Kho: PX42"] -->|xuất 2 bộ| DH
    GD["Cổng: GD42"] -->|thu 900.000| DH
    E["Sự kiện E7, nhận 2 lần"] -->|thông báo cùng khoản thu| GD
    HD["ERP: HD42"] -->|nghĩa vụ 900.000| DH
    PT["ERP: PT42"] -->|ghi nhận khoản thu| GD
    PT -->|đối trừ| HD
    TR["Bán hàng: TR42"] -->|trả 1 bộ| DH
    NK["Kho: NK42"] -->|nhận lại đạt| TR
    DC["ERP: DC42"] -->|giảm nghĩa vụ 450.000| TR
    DC -->|điều chỉnh| HD
    HT["Cổng: HT42"] -->|hoàn 450.000| TR
    HT -->|tham chiếu thu gốc| GD
```

Sơ đồ chỉ minh họa quan hệ mã, không phải thứ tự phát thông điệp hay quyền gọi API. Đặc biệt, mũi tên HT42 → TR42 không cấp cho người bán quyền sửa giao dịch cổng.

## 7. Chụp trạng thái theo thời điểm, không nhìn bằng dữ liệu tương lai

Bảng này phản ánh dữ kiện đã được cung cấp đến từng mốc trong luồng chính. Khi vận hành thật, cần thêm giờ nhận dữ liệu để biết một liên kết chưa có là do chưa phát sinh hay đồng bộ chậm.

| Mốc | Liên kết và kết quả được biết đến lúc đó | Không được kết luận |
|---|---|---|
| 09:06 | CH42–DH42–L1; GH42 giữ 2 bộ; DH42–GD42 thu 900.000; E7 nhận hai lần nhưng chỉ một giao dịch | Chưa có PX42, HD42, PT42 trong dòng thời gian; không tự gắn mã tương lai hoặc tạo PT thứ hai |
| 11:02 | Thêm PX42 xuất 2 bộ, bằng chứng khách nhận đủ 11:00; HD42 và PT42 gắn với đơn/khoản thu, phải thu đã đối trừ | Chưa có TR42, NK42, DC42, HT42; không ghi đơn đã trả hàng |
| 15:30 | Thêm TR42, NK42 đạt 1 bộ, DC42 giảm 450.000, HT42 hoàn thành 450.000 | Không coi HT42 là một khoản thu và không cộng DC42 như một khoản hoàn tiền ở cổng |

Các phép kiểm tổng hợp, tính từ bản ghi nghiệp vụ duy nhất thay vì số dòng nối:

- **09:06:** vật lý 3 bộ; đang giữ 2; khả dụng `3 − 2 = 1`. Thu cổng là 900.000 đồng, không phải 1.800.000 đồng.
- **11:02:** vật lý `3 − 2 = 1`; không còn giữ; nghĩa vụ 900.000 được đối trừ bằng khoản thu 900.000, công nợ bằng 0.
- **15:30:** tồn đạt `3 − 2 + 1 = 2`; bán ròng `2 − 1 = 1` bộ. Nghĩa vụ sau điều chỉnh `900.000 − 450.000 = 450.000`. Tiền thu ròng `900.000 − 450.000 = 450.000`; công nợ bằng 0 theo dữ kiện đã hoàn tất đối trừ/điều chỉnh.

E7, PT42 và GD42 không phải ba nguồn tiền được cộng vào cùng phép tính. Để kiểm tiền thu ròng, lấy giao dịch thu/hoàn cuối cùng từ cổng và khử trùng theo khóa giao dịch nguồn. Để kiểm công nợ, dùng chứng từ và phân bổ đối trừ trong ERP, sau đó so với nghĩa vụ của đơn.

### Tránh phép nối nhân dòng

Giả sử một báo cáo mở rộng có 2 phiếu xuất và 2 giao dịch thu cho cùng đơn. Nối cả hai bảng chi tiết vào đơn có thể tạo `2 × 2 = 4` dòng. Tổng tiền thu sẽ bị nhân đôi, dù từng liên kết đều đúng.

Cách đặc tả an toàn:

1. Chốt báo cáo cần một dòng cho đơn hay một dòng cho giao dịch.
2. Loại bản giao lại sự kiện ở lớp tiếp nhận; không loại các giao dịch khác mã chỉ vì bằng nhau về số tiền.
3. Tổng hợp thực xuất theo đơn từ phân bổ phiếu xuất, tổng hợp thu/hoàn theo đơn từ phân bổ giao dịch duy nhất.
4. Chỉ nối các kết quả đã tổng hợp cùng cấp; kiểm tra tổng trước và sau phép nối phải bằng nhau.

`SUM(DISTINCT amount)` không phải cách sửa tổng quát: hai giao dịch hợp lệ khác nhau có thể cùng số tiền và đều phải được tính.

## 8. Liên kết thiếu, mâu thuẫn và nhánh đến muộn

| Dấu hiệu | Cách ghi nhận và xử lý |
|---|---|
| Cổng đã thu nhưng chưa tìm thấy đơn | Giữ giao dịch nguồn, ghi chờ tìm tham chiếu; không tạo đơn giả và không tự gán vào đơn gần giờ nhất |
| Đơn có một mã cổng nhưng mã đó tham chiếu đơn khác | Đánh dấu mâu thuẫn, khóa xác nhận đối soát của liên kết; kế toán kiểm chứng với nguồn |
| ERP chưa có PT42 sau khi đã có GD42 | Phân biệt chưa đến giờ hạch toán, chậm đồng bộ và lỗi thật theo thời hạn đã thỏa thuận; không ghi thêm lần thu |
| CRM báo hoàn nhưng cổng còn chờ | Tra HT42 tại cổng, giữ dòng chờ đối soát; không tạo lệnh hoàn thứ hai |
| Có TR42 nhưng chưa có bằng chứng NK42 đạt | Giữ quan hệ trả hàng ở trạng thái đang xử lý; không tự ghi đã nhập lại tồn đạt |
| Nhánh 09:18 thu đến sau hết hàng | Giữ khoản thu và liên hệ với DH42; GH42 đã giải phóng, không tạo PX42; yêu cầu hoàn đủ với mã riêng |

Với nhánh 09:18, kế toán/nhân sự thanh toán được phân quyền xác minh mã, số tiền và trạng thái giao dịch trực tiếp ở cổng, rồi đối soát độc lập. Bộ phận bán hàng/hỗ trợ khách thông báo đơn không thể giao do hàng đã hết và tình trạng hoàn, dựa trên kết quả đã xác minh. Người bán không tự tạo hay sửa giao dịch nguồn. Quản lý khác người đề nghị duyệt yêu cầu hoàn trong phạm vi ủy quyền.

Bảng liên kết của nhánh này cần để rõ các mục còn thiếu: mã yêu cầu hoàn riêng, người duyệt, mã giao dịch hoàn và xác nhận cuối. Khi cổng mới báo đang xử lý, tiền ròng vẫn chưa được kết luận bằng 0. Chỉ sau xác nhận hoàn đủ 900.000 đồng mới đóng chênh lệch tiền. Đây là nhánh độc lập, không được nhập chung với kết quả bán ròng một bộ của luồng chính.

## 9. Quyền sửa liên kết và bằng chứng nghiệm thu

Bảng liên kết có thể giúp đọc dữ liệu xuyên hệ thống nhưng không được mở rộng quyền nghiệp vụ của người đọc. Chỉ cho người dùng thấy các đơn vị, kho và giao dịch thuộc phạm vi được phép.

| Vai trò | Trách nhiệm liên quan bảng mã | Giới hạn |
|---|---|---|
| Bán hàng | Xác nhận DH42/L1, nguồn CH42 và đề nghị TR42 | Không tự duyệt hoàn của mình, không ghi GD42/HT42 |
| Kho | Xác nhận GH42, PX42, NK42 và số thực nhận/kiểm đạt | Không sửa giá hoàn hoặc gắn giao dịch hoàn để làm khớp tiền |
| Quản lý | Duyệt yêu cầu hoàn đúng phạm vi, ủy quyền còn hiệu lực | Không duyệt khi là người đề nghị hoặc ngoài thẩm quyền |
| Kế toán | Xác minh liên hệ giao dịch–chứng từ, đối trừ, theo dõi chênh lệch | Không sửa giao dịch nguồn; không xuất dữ liệu đơn vị khác |

Liên kết TR42–HT42 cần truy được người đề nghị, người duyệt, giờ duyệt, phiên bản ủy quyền và kết quả cổng. Việc ghi đủ hai mã không thay thế kiểm tra phân tách nhiệm vụ.

### Tiêu chí nghiệm thu mẫu

| Mã | Tình huống kiểm thử | Kết quả mong đợi |
|---|---|---|
| LK-01 | Tra CH42 trong phạm vi được quyền | Tìm DH42 và truy được L1, các mã kho, cổng, ERP qua quan hệ có loại rõ ràng |
| LK-02 | Nhận E7 lần hai | Lưu dấu vết nhận lại; chỉ một GD42 thu 900.000, không phát sinh phiếu thu mới vì nhận trùng |
| LK-03 | Tra dòng L1 của DH42 | Không lẫn L1 của đơn khác; hiện phân bổ giữ/xuất/trả đúng dòng |
| LK-04 | Xem tại 09:06 | Không hiển thị chứng từ phát sinh sau mốc như thể đã tồn tại lúc đó |
| LK-05 | DC42 và HT42 cùng 450.000 | Hiện hai loại đối tượng khác nhau; nghĩa vụ và dòng tiền không bị cộng trùng |
| LK-06 | Người đề nghị hoàn đồng thời là người duyệt | Không được hoàn tất phê duyệt; có dấu vết từ chối, không dùng liên kết mã để vượt quyền |
| LK-07 | Hai đơn ở hai đơn vị trùng mã ngắn | Không tự nối chéo đơn vị; khóa nguồn và phạm vi truy cập vẫn phân biệt |
| LK-08 | Kho đã hết hàng khi nhận khoản thu muộn | Khoản thu vẫn truy vết được; không sinh phiếu xuất giả; có mục theo dõi hoàn riêng tới xác nhận cuối |
| LK-09 | Một mã chưa đủ bằng chứng liên kết | Hiện chờ xác minh/mâu thuẫn cùng chủ xử lý, không trình bày như đã đối soát thành công |
| LK-10 | Báo cáo có nhiều phiếu xuất và nhiều giao dịch | Tổng tiền/số lượng trước và sau nối không đổi; không dùng số dòng liên kết làm số giao dịch |

Ngoài ca kiểm thử, hồ sơ bàn giao cần có danh sách trường nguồn, phạm vi duy nhất của mã, bảng loại quan hệ, quy tắc chống trùng, thời hạn chờ đồng bộ và người xử lý từng loại chênh lệch. BA xác nhận các quy tắc này với chủ nghiệp vụ trước khi dùng bảng để nghiệm thu.

## 10. Những câu hỏi BA nên mang vào buổi khảo sát

- Cơ hội có thể tạo nhiều đơn không? Bằng chứng chuyển đổi được ghi ở CRM hay bán hàng?
- Một phiếu xuất hoặc một giao dịch thu có thể phục vụ nhiều đơn không? Phân bổ được lưu ở đâu?
- Mã giao dịch có duy nhất xuyên tài khoản cổng không? Mã sự kiện có giữ nguyên khi gửi lại không?
- Chứng từ ERP lưu tham chiếu khoản thu/đơn gốc ở trường nào? Ai chịu trách nhiệm khi thiếu?
- Khi trả một phần, yêu cầu trả, nhập lại, điều chỉnh nghĩa vụ và hoàn tiền nối với nhau bằng khóa nào?
- Người dùng được sửa bảng nối hay chỉ gửi đề nghị sửa? Ai duyệt sửa và nhật ký giữ được gì?
- Sau bao lâu một liên kết chờ đồng bộ trở thành ngoại lệ phải xử lý? Khách cần nhận thông tin từ ai?

**Điểm chốt:** một bảng liên kết tốt bảo toàn danh tính và thẩm quyền của từng nguồn. Nó giúp giải thích vì sao CH42, DH42, PX42, GD42 và HD42 cùng thuộc một chuỗi nghiệp vụ, nhưng không biến chúng thành một bản ghi, không nhân tiền khi nối và không che đi những bằng chứng còn thiếu.
