# Business impact analysis

Business Impact Analysis (BIA – phân tích tác động kinh doanh) là quá trình xác định các hoạt động, sản phẩm và dịch vụ mà tổ chức cần duy trì hoặc khôi phục khi xảy ra gián đoạn, đồng thời đánh giá hậu quả nếu những hoạt động đó không thể thực hiện trong các khoảng thời gian khác nhau. BIA giúp tổ chức hiểu hoạt động nào quan trọng, mức gián đoạn nào có thể chấp nhận, nguồn lực nào cần để phục hồi và thứ tự ưu tiên khi năng lực bị giới hạn.

Trong quản trị liên tục kinh doanh, BIA tạo cơ sở cho việc xây dựng chiến lược duy trì hoạt động, kế hoạch ứng phó, kế hoạch phục hồi CNTT và phân bổ nguồn lực. Một tổ chức có thể sở hữu nhiều hệ thống quan trọng, nhưng không phải hệ thống nào cũng tạo ra tác động nghiệp vụ giống nhau. BIA bắt đầu từ sản phẩm, dịch vụ và hoạt động cần duy trì, sau đó lần theo con người, quy trình, dữ liệu, công nghệ, địa điểm, nhà cung cấp và các phụ thuộc cần thiết để khôi phục.

Đối với SECURITY_GOVERNANCE_RISK, BIA kết nối đánh giá tác động với risk appetite, phân loại tài sản, phụ thuộc bên thứ ba, khả năng phục hồi và trách nhiệm quản trị. Kết quả cần được chủ sở hữu nghiệp vụ xác nhận, được sử dụng để đặt mục tiêu phục hồi có căn cứ và được rà soát khi mô hình hoạt động thay đổi. BIA không chỉ là một bảng xếp hạng ứng dụng; đó là hồ sơ giải thích vì sao một hoạt động cần được phục hồi trước, điều gì sẽ xảy ra nếu bị gián đoạn và tổ chức cần năng lực tối thiểu nào để tiếp tục phục vụ.

## 1. Business Impact Analysis là gì?

BIA là phương pháp có cấu trúc để xác định và đánh giá tác động của việc gián đoạn hoạt động theo thời gian. Hoạt động gián đoạn có thể do sự cố công nghệ, mất điện, thiên tai, dịch bệnh, lỗi con người, sự cố an ninh mạng, mất địa điểm, nhà cung cấp ngừng dịch vụ hoặc thiếu nhân sự chủ chốt.

Kết quả BIA thường cho biết:

- Sản phẩm, dịch vụ và hoạt động nào cần duy trì hoặc khôi phục.
- Tác động của gián đoạn tăng lên như thế nào theo thời gian.
- Thời điểm mà tác động trở nên không thể chấp nhận.
- Mức dịch vụ tối thiểu cần đạt khi hoạt động trở lại.
- Thời gian mục tiêu để khôi phục hoạt động và công nghệ hỗ trợ.
- Mức mất dữ liệu tối đa có thể chấp nhận theo nhu cầu nghiệp vụ.
- Nhân sự, kỹ năng, cơ sở, công nghệ, thông tin và nhà cung cấp cần thiết.
- Quan hệ phụ thuộc và thứ tự khôi phục giữa các hoạt động.
- Những giả định, giới hạn và quyết định cần được quản lý phê duyệt.

BIA không dự đoán chính xác mọi sự cố. Mục tiêu là tạo hiểu biết đủ tin cậy về hậu quả và nhu cầu phục hồi để tổ chức chuẩn bị trước, ra quyết định nhất quán và giảm thời gian gián đoạn.

### 1.1. BIA khác với Risk Assessment

Risk Assessment đánh giá rủi ro từ các sự kiện không chắc chắn, thường xem xét nguyên nhân, likelihood, impact và hiệu lực kiểm soát. BIA tập trung vào hậu quả của việc một hoạt động bị gián đoạn, đặc biệt là cách tác động thay đổi theo thời gian và nhu cầu phục hồi.

| Nội dung | Business Impact Analysis | Risk Assessment |
|---|---|---|
| Câu hỏi chính | Nếu hoạt động bị gián đoạn, điều gì xảy ra và khi nào tác động không thể chấp nhận? | Điều gì có thể xảy ra, khả năng xảy ra và mức rủi ro là bao nhiêu? |
| Điểm xuất phát | Sản phẩm, dịch vụ, hoạt động và mục tiêu nghiệp vụ | Tài sản, mối đe dọa, điểm yếu, sự kiện rủi ro |
| Trọng tâm thời gian | Tác động tích lũy theo thời gian gián đoạn | Khả năng và tác động của kịch bản rủi ro trong khoảng đánh giá |
| Kết quả | Mức ưu tiên, MTPD/MAO, RTO, RPO, MBCO, nguồn lực và phụ thuộc | Risk rating, kiểm soát, xử lý và residual risk |
| Sử dụng | Chiến lược và kế hoạch liên tục, phục hồi và phân bổ năng lực | Lựa chọn biện pháp giảm thiểu, chấp nhận, chuyển giao hoặc tránh rủi ro |

Hai hoạt động bổ trợ cho nhau. Risk Assessment có thể xác định kịch bản như ransomware hoặc mất nhà cung cấp; BIA giúp hiểu gián đoạn do kịch bản đó sẽ ảnh hưởng đến hoạt động nào và mức độ nghiêm trọng tăng theo thời gian ra sao.

### 1.2. BIA không phải là Business Continuity Plan

BIA xác định nhu cầu và ưu tiên phục hồi. Business Continuity Plan (BCP) mô tả cách tổ chức ứng phó, duy trì hoạt động ở mức chấp nhận được và phục hồi. Disaster Recovery Plan (DRP) thường tập trung vào khôi phục công nghệ, hạ tầng và dữ liệu. BIA cung cấp đầu vào cho các kế hoạch này, nhưng bản thân BIA không thay thế hướng dẫn hành động trong sự cố.

## 2. Mục tiêu và giá trị của BIA

BIA giúp lãnh đạo và chủ sở hữu hoạt động ra quyết định dựa trên hậu quả nghiệp vụ thay vì chỉ dựa vào mức độ quan trọng kỹ thuật hoặc nhận định chủ quan.

- Xác định các hoạt động cần ưu tiên duy trì và khôi phục.
- Hiểu tác động tài chính và phi tài chính theo từng mốc gián đoạn.
- Xác định thời gian gián đoạn tối đa có thể chấp nhận.
- Đặt mục tiêu phục hồi phù hợp với nhu cầu nghiệp vụ.
- Xác định mức hoạt động tối thiểu trong giai đoạn phục hồi.
- Nhận diện nguồn lực và phụ thuộc có thể làm chậm phục hồi.
- Phát hiện điểm tập trung, điểm lỗi đơn và phụ thuộc nhà cung cấp.
- Cung cấp căn cứ để lựa chọn chiến lược liên tục và phục hồi.
- Hỗ trợ quyết định đầu tư, dự phòng, kiểm thử và đào tạo.
- Tạo bằng chứng về trách nhiệm, giả định và quyết định của lãnh đạo.

Nếu không có BIA, tổ chức có thể đầu tư dự phòng cho một hệ thống ít tác động trong khi bỏ sót một quy trình thủ công hoặc một nhà cung cấp nhỏ nhưng không thể thay thế. BIA giúp đưa nguồn lực hạn chế đến đúng hoạt động và đúng khoảng thời gian cần thiết.

## 3. Nguyên tắc và phạm vi thực hiện BIA

BIA cần được thiết kế phù hợp với quy mô, mức độ phức tạp, nghĩa vụ và bối cảnh hoạt động của tổ chức. Phạm vi có thể là toàn tổ chức, một đơn vị, một sản phẩm/dịch vụ, một địa điểm hoặc một chuỗi cung ứng trọng yếu.

### 3.1. Bắt đầu từ sản phẩm và dịch vụ

Nên xác định tổ chức cung cấp sản phẩm hoặc dịch vụ gì, cho ai, thông qua hoạt động nào và với cam kết nào. Từ đó xác định các hoạt động cần thiết để cung cấp sản phẩm/dịch vụ. Nếu bắt đầu từ danh sách máy chủ hoặc ứng dụng, BIA có thể bỏ sót quy trình, con người và phụ thuộc phi công nghệ.

### 3.2. Đánh giá tác động theo thời gian

Một hoạt động có thể chịu tác động nhỏ trong vài giờ đầu nhưng trở nên nghiêm trọng sau một ngày hoặc một tuần. Cần đánh giá các khoảng thời gian phù hợp với đặc thù hoạt động, ví dụ dưới 4 giờ, 4–24 giờ, 1–3 ngày, 4–7 ngày và trên 7 ngày. Các mốc phải đủ chi tiết để thấy thời điểm tác động vượt ngưỡng.

### 3.3. Xem xét nhiều loại tác động

Không chỉ đo thiệt hại doanh thu. Cần xem xét nghĩa vụ pháp lý, hợp đồng, an toàn con người, dữ liệu, khách hàng, vận hành, uy tín, thị trường và mục tiêu chiến lược. Một hoạt động ít doanh thu trực tiếp vẫn có thể có tác động nghiêm trọng nếu gián đoạn khiến tổ chức vi phạm nghĩa vụ hoặc không thể thực hiện chức năng thiết yếu.

### 3.4. Dựa trên dữ liệu và xác nhận của owner

BIA thường sử dụng phỏng vấn, workshop, hồ sơ vận hành, dữ liệu tài chính, SLA, lịch sử sự cố và thông tin hệ thống. Ý kiến chuyên gia là cần thiết nhưng cần phân biệt ước lượng với dữ liệu đã xác minh. Chủ sở hữu nghiệp vụ phải xác nhận kết quả và giả định trong phạm vi trách nhiệm.

### 3.5. Không nhầm criticality với mức ưu tiên phục hồi

Một tài sản được phân loại critical có thể hỗ trợ nhiều hoạt động với mức độ khác nhau. Ngược lại, một hoạt động có thể phụ thuộc vào nhiều tài sản không được gắn nhãn critical riêng lẻ. Mức ưu tiên phục hồi phải được xác định từ tác động nghiệp vụ và quan hệ phụ thuộc, không chỉ sao chép nhãn criticality của hệ thống.

## 4. Xác định đối tượng và ranh giới BIA

Trước khi thu thập dữ liệu, cần xác định đối tượng được đánh giá và ranh giới để các đơn vị hiểu thống nhất.

### 4.1. Các cấp độ phân tích

| Cấp độ | Đối tượng | Ví dụ |
|---|---|---|
| Enterprise | Năng lực hoặc dịch vụ cấp tổ chức | Xử lý đơn hàng, cung cấp dịch vụ tài chính |
| Product / service | Sản phẩm hoặc dịch vụ cung cấp cho khách hàng | Nền tảng thanh toán trực tuyến |
| Business function | Chức năng hoặc đơn vị nghiệp vụ | Vận hành khách hàng, tài chính, nhân sự |
| Business activity / process | Hoạt động cụ thể tạo ra đầu ra | Xác thực giao dịch, đối soát, phát hành hóa đơn |
| Resource / dependency | Nguồn lực hỗ trợ hoạt động | Nhân sự, ứng dụng, cơ sở, dữ liệu, nhà cung cấp |

Nên duy trì quan hệ từ sản phẩm/dịch vụ đến hoạt động và nguồn lực. Nếu một quy trình được nhiều đơn vị cùng thực hiện, cần xác định ranh giới trách nhiệm và điểm bàn giao.

### 4.2. Xác định phạm vi loại trừ

Nếu một hoạt động hoặc địa điểm bị loại khỏi phạm vi, cần ghi lý do, người phê duyệt và cách quản lý rủi ro còn lại. Không nên loại bỏ một phụ thuộc chỉ vì nó do nhà cung cấp vận hành hoặc nằm ngoài hệ thống CNTT nội bộ.

### 4.3. Xác định giả định

Ví dụ về giả định:

- Một số nhân sự chủ chốt có thể làm việc từ xa.
- Nhà cung cấp có thể hỗ trợ theo SLA đã ký.
- Bản sao dữ liệu có thể truy cập độc lập với môi trường production.
- Một số giao dịch có thể được xử lý thủ công trong thời gian ngắn.
- Cơ quan hoặc đối tác vẫn có kênh liên lạc thay thế.

Giả định cần được kiểm chứng. Nếu kế hoạch phục hồi phụ thuộc vào giả định chưa được xác nhận, cần ghi rõ giới hạn và hành động kiểm tra.

## 5. Quy trình thực hiện Business Impact Analysis

Một quy trình BIA điển hình gồm chuẩn bị, xác định hoạt động, thu thập dữ liệu, phân tích tác động, xác định mục tiêu phục hồi, lập bản đồ phụ thuộc, xác nhận và duy trì.

```mermaid
flowchart TD
    A[Thiết lập mục tiêu và phạm vi BIA] --> B[Xác định sản phẩm, dịch vụ và hoạt động]
    B --> C[Thu thập dữ liệu từ business owner]
    C --> D[Xác minh thông tin và nguồn bằng chứng]
    D --> E[Đánh giá tác động theo thời gian]
    E --> F[Xác định MTPD, RTO, RPO và MBCO]
    F --> G[Phân tích nguồn lực và phụ thuộc]
    G --> H[Ưu tiên hoạt động và nhu cầu phục hồi]
    H --> I[Workshop, challenge và phê duyệt]
    I --> J[Tổng hợp báo cáo BIA và kế hoạch hành động]
    J --> K[Rà soát khi có thay đổi và theo chu kỳ]
```

### 5.1. Bước 1 – Thiết lập mục tiêu và phạm vi

Xác định mục đích, đơn vị, dịch vụ, địa điểm, thời gian đánh giá, tiêu chí tác động, người tham gia, cách phê duyệt và lịch thực hiện. Nêu rõ BIA được dùng cho kế hoạch liên tục, phục hồi CNTT, quản trị nhà cung cấp hay một chương trình cụ thể.

### 5.2. Bước 2 – Xác định sản phẩm, dịch vụ và hoạt động

Lập danh sách sản phẩm/dịch vụ, khách hàng, nghĩa vụ và hoạt động cần thiết để cung cấp chúng. Mô tả đầu vào, đầu ra, chủ sở hữu, thời gian vận hành và đơn vị phối hợp. Phân rã hoạt động đến mức đủ để xác định tác động và nhu cầu nguồn lực.

### 5.3. Bước 3 – Thu thập dữ liệu

Sử dụng bảng câu hỏi, phỏng vấn, workshop, dữ liệu vận hành, tài chính, hợp đồng và lịch sử sự cố. Người cung cấp thông tin cần hiểu định nghĩa các chỉ số, đơn vị đo, khoảng thời gian và giả định.

### 5.4. Bước 4 – Xác minh dữ liệu

Đối chiếu với hồ sơ thực tế như khối lượng giao dịch, SLA, số lượng khách hàng, thời gian xử lý, lịch cao điểm, hợp đồng, danh mục hệ thống và kết quả diễn tập. Làm rõ các ước lượng quá lạc quan hoặc mâu thuẫn giữa các đơn vị.

### 5.5. Bước 5 – Đánh giá tác động theo thời gian

Xác định hậu quả nếu hoạt động không thể thực hiện tại các mốc thời gian khác nhau. Phân biệt tác động trực tiếp, tác động tích lũy và tác động dây chuyền. Ghi nhận khi nào mỗi loại tác động vượt ngưỡng chấp nhận.

### 5.6. Bước 6 – Xác định mục tiêu phục hồi

Từ đường cong tác động, xác định MTPD/MAO, RTO, RPO và MBCO phù hợp. Kiểm tra các mục tiêu có nhất quán với nhau và khả thi với năng lực hiện tại không.

### 5.7. Bước 7 – Phân tích nguồn lực và phụ thuộc

Xác định con người, kỹ năng, địa điểm, thiết bị, ứng dụng, dữ liệu, nhà cung cấp, tiện ích và thông tin cần để duy trì hoặc phục hồi hoạt động. Lập quan hệ phụ thuộc và các điểm lỗi đơn.

### 5.8. Bước 8 – Ưu tiên hoạt động

Xếp thứ tự dựa trên tác động theo thời gian, nghĩa vụ, phụ thuộc, mức dịch vụ tối thiểu và khả năng phục hồi. Xem xét cả năng lực giới hạn: không thể giả định tất cả hoạt động đều khôi phục đồng thời.

### 5.9. Bước 9 – Thẩm định và phê duyệt

Tổ chức workshop để challenge giả định, đối chiếu phụ thuộc giữa các đơn vị và xử lý xung đột ưu tiên. Business owner xác nhận nội dung; người có thẩm quyền phê duyệt mục tiêu và các rủi ro còn lại.

### 5.10. Bước 10 – Chuyển kết quả thành kế hoạch

Chuyển các khoảng trống về nguồn lực, công nghệ, nhà cung cấp và mục tiêu phục hồi thành hành động cụ thể. Liên kết kết quả BIA với BCP, DRP, incident response, crisis management và chương trình đầu tư.

## 6. Đánh giá tác động theo thời gian

Điểm đặc trưng của BIA là tác động thường tăng theo thời gian gián đoạn. Một quy trình có thể chịu được vài giờ nhưng không thể tiếp tục nếu gián đoạn kéo dài qua ngày làm việc, kỳ thanh toán hoặc thời hạn hợp đồng.

### 6.1. Các nhóm tác động

| Nhóm tác động | Câu hỏi đánh giá | Ví dụ |
|---|---|---|
| Financial | Doanh thu, chi phí, tiền phạt, tổn thất tài sản thay đổi ra sao? | Không xử lý được giao dịch, phát sinh chi phí khắc phục |
| Customer / service | Khách hàng nào bị ảnh hưởng, số lượng và mức độ ra sao? | Không thể đăng nhập hoặc nhận dịch vụ |
| Legal / regulatory | Nghĩa vụ pháp lý, thời hạn hoặc điều khoản nào bị ảnh hưởng? | Không gửi báo cáo đúng hạn |
| Contractual | Có vi phạm SLA, hợp đồng hoặc cam kết đối tác không? | Không đạt thời gian cung cấp dịch vụ đã cam kết |
| Operational | Quy trình nào bị dừng, tồn đọng tăng ra sao? | Đơn hàng chờ xử lý, đối soát bị trì hoãn |
| People / safety | Có ảnh hưởng đến sức khỏe, an toàn hoặc khả năng làm việc của con người không? | Không thể tiếp cận cơ sở hoặc hệ thống an toàn |
| Data / information | Dữ liệu có thể mất, sai lệch, không sẵn sàng hoặc không thể truy cập không? | Mất dữ liệu giao dịch hoặc hồ sơ khách hàng |
| Reputation | Niềm tin, truyền thông và quan hệ với đối tác bị ảnh hưởng thế nào? | Khách hàng mất niềm tin sau gián đoạn kéo dài |
| Strategic | Mục tiêu chiến lược hoặc lợi thế cạnh tranh bị ảnh hưởng ra sao? | Trễ ra mắt sản phẩm hoặc mất cơ hội thị trường |

### 6.2. Đường cong tác động

Tổ chức nên ghi nhận tác động tại các mốc phù hợp thay vì chỉ đưa ra một mức severity chung. Ví dụ minh họa:

| Thời gian gián đoạn | Tác động vận hành | Tác động khách hàng/tài chính | Tác động pháp lý/uy tín |
|---|---|---|---|
| 0–2 giờ | Có thể xử lý tồn đọng bằng năng lực dự phòng | Ảnh hưởng hạn chế | Chưa phát sinh vi phạm thời hạn |
| 2–8 giờ | Tồn đọng tăng, cần điều phối thủ công | Một phần khách hàng không dùng được dịch vụ | Bắt đầu có nguy cơ không đạt SLA |
| 8–24 giờ | Năng lực dự phòng suy giảm | Tổn thất và khiếu nại tăng | Có thể ảnh hưởng cam kết quan trọng |
| 1–3 ngày | Quy trình liên quan bị tắc nghẽn | Thiệt hại đáng kể và khách hàng chuyển dịch | Nguy cơ vi phạm nghĩa vụ hoặc mất uy tín |
| Trên 3 ngày | Khó duy trì hoạt động ở mức chấp nhận được | Tổn thất lớn, khả năng mất khách hàng | Tác động nghiêm trọng và kéo dài |

Các mức trong bảng chỉ minh họa cách phân tích. Mỗi tổ chức cần xác định mốc thời gian, ngưỡng tác động và tiêu chí riêng theo sản phẩm, dịch vụ và nghĩa vụ.

### 6.3. Tác động trực tiếp và tác động dây chuyền

Một hoạt động bị gián đoạn có thể làm nhiều hoạt động khác ngừng theo. Ví dụ, nếu hệ thống định danh không hoạt động, nhân viên không thể truy cập ứng dụng nghiệp vụ; nếu nhà cung cấp thanh toán dừng dịch vụ, đơn hàng không thể hoàn tất và bộ phận chăm sóc khách hàng nhận thêm yêu cầu. BIA cần ghi nhận tác động dây chuyền để tránh đánh giá thấp mức độ quan trọng của hoạt động hỗ trợ.

### 6.4. Tác động theo mùa vụ và thời điểm cao điểm

Gián đoạn trong ngày bình thường có thể khác đáng kể so với cuối tháng, mùa bán hàng, kỳ quyết toán hoặc thời hạn báo cáo. Cần xác định thời điểm cao điểm, khối lượng tối đa, năng lực dự phòng và tác động nếu gián đoạn trùng với các mốc đó.

## 7. MTPD, MAO, RTO, RPO và MBCO

Các mục tiêu phục hồi là kết quả quan trọng của BIA. Chúng cần được định nghĩa thống nhất để business, IT, security và nhà cung cấp không hiểu khác nhau.

### 7.1. MTPD – Maximum Tolerable Period of Disruption

MTPD là khoảng thời gian tối đa mà một hoạt động có thể bị gián đoạn trước khi tác động trở nên không thể chấp nhận đối với tổ chức. MTPD xuất phát từ phân tích tác động nghiệp vụ và cần được xác định cho từng hoạt động hoặc dịch vụ trong phạm vi.

MTPD không phải là lời hứa rằng tổ chức sẽ phục hồi đúng vào thời điểm đó. Đây là giới hạn chịu đựng; kế hoạch cần đặt mục tiêu phục hồi sớm hơn để có khoảng đệm cho kiểm thử, ổn định và xử lý tồn đọng.

### 7.2. MAO – Maximum Acceptable Outage

MAO thường được dùng để chỉ thời gian gián đoạn tối đa có thể chấp nhận. Một số tổ chức sử dụng MAO gần như đồng nghĩa với MTPD; tổ chức khác định nghĩa hai thuật ngữ khác nhau. Cần quy định từ điển thuật ngữ nội bộ để tránh gán hai giá trị không nhất quán cho cùng hoạt động.

### 7.3. RTO – Recovery Time Objective

RTO là khoảng thời gian mục tiêu để khôi phục sản phẩm, dịch vụ, hệ thống hoặc hoạt động đến mức được xác định sau gián đoạn. RTO thường phải ngắn hơn MTPD để còn thời gian xác minh, xử lý tồn đọng và đưa hoạt động về trạng thái ổn định.

RTO cần xác định điểm bắt đầu đo, điều kiện được coi là phục hồi và mức năng lực cần đạt. Ví dụ, “khôi phục trong 4 giờ” cần làm rõ 4 giờ tính từ lúc tuyên bố sự cố, lúc phát hiện hay lúc hoạt động thực sự ngừng; hệ thống chỉ khởi động hay đã xử lý được giao dịch nghiệp vụ.

### 7.4. RPO – Recovery Point Objective

RPO là mức mất dữ liệu tối đa có thể chấp nhận, thường được biểu thị bằng khoảng thời gian dữ liệu. Nếu RPO là 30 phút, tổ chức đặt mục tiêu rằng khi phục hồi, lượng dữ liệu bị mất không vượt quá khoảng 30 phút hoạt động đã phát sinh trước thời điểm gián đoạn, theo cách đo đã thống nhất.

RPO không phải thời gian khôi phục dịch vụ. RPO ảnh hưởng đến tần suất sao lưu, replication, ghi log giao dịch và thiết kế dữ liệu. Một hệ thống có RTO ngắn nhưng RPO dài vẫn có thể phục hồi nhanh với dữ liệu cũ hơn mức nghiệp vụ chấp nhận.

### 7.5. MBCO – Minimum Business Continuity Objective

MBCO là mức sản phẩm hoặc dịch vụ tối thiểu mà tổ chức cần cung cấp trong thời gian gián đoạn hoặc phục hồi. Ví dụ, nền tảng thanh toán có thể chỉ xử lý một phần loại giao dịch, giới hạn số lượng hoặc phục vụ nhóm khách hàng ưu tiên trước khi khôi phục đầy đủ.

MBCO cần mô tả đầu ra, năng lực, nhóm khách hàng, giờ vận hành và điều kiện chấp nhận. Nếu chỉ ghi “vận hành ở mức tối thiểu”, các nhóm sẽ khó biết cần chuẩn bị con người, hệ thống và quy trình nào.

### 7.6. Quan hệ giữa các mục tiêu

Thông thường:

\[
RTO < MTPD
\]

RPO được xác định độc lập theo mức mất dữ liệu chấp nhận được; không thể suy ra RPO từ RTO. MBCO mô tả mức dịch vụ cần cung cấp trong giai đoạn phục hồi, có thể được đạt trước khi khôi phục toàn bộ hoạt động.

| Mục tiêu | Đo lường | Câu hỏi nghiệp vụ |
|---|---|---|
| MTPD / MAO | Thời gian gián đoạn tối đa | Khi nào tác động trở nên không thể chấp nhận? |
| RTO | Thời gian phục hồi mục tiêu | Cần đưa hoạt động trở lại trong bao lâu? |
| RPO | Khoảng thời gian dữ liệu có thể mất | Có thể chấp nhận mất dữ liệu của bao lâu? |
| MBCO | Mức dịch vụ tối thiểu | Cần cung cấp tối thiểu điều gì trong giai đoạn phục hồi? |

### 7.7. Ví dụ mục tiêu

Giả sử hoạt động xác nhận thanh toán có MTPD là 8 giờ. Business owner xác định cần khôi phục dịch vụ trong 3 giờ, dữ liệu giao dịch không được mất quá 15 phút và mức dịch vụ tối thiểu là xử lý được các giao dịch thiết yếu cho khách hàng hiện hữu. Khi đó RTO = 3 giờ, RPO = 15 phút, MBCO mô tả phạm vi giao dịch tối thiểu và MTPD = 8 giờ. Các giá trị chỉ là ví dụ; tổ chức phải xác nhận tính khả thi và tác động thực tế.

## 8. Xác định nguồn lực cần thiết

Hoạt động không thể phục hồi nếu thiếu một nguồn lực trọng yếu, ngay cả khi hệ thống CNTT đã hoạt động. BIA cần nhận diện nguồn lực theo từng hoạt động và theo mức năng lực tối thiểu.

| Nhóm nguồn lực | Nội dung cần xác định | Ví dụ |
|---|---|---|
| People | Số lượng, kỹ năng, vị trí, ca làm, người thay thế | Chuyên viên vận hành, người phê duyệt, nhân sự trực |
| Premises | Địa điểm, phòng làm việc, khu vực an toàn, tiện ích | Văn phòng dự phòng, trung tâm vận hành |
| Technology | Ứng dụng, hạ tầng, thiết bị, mạng, endpoint | ERP, IAM, database, network, laptop |
| Information / data | Hồ sơ, dữ liệu, tài liệu, cấu hình và bản sao | Danh sách giao dịch, quy trình, contact list |
| Suppliers | Nhà cung cấp và dịch vụ hỗ trợ | Cloud, viễn thông, thanh toán, logistics |
| Equipment / materials | Thiết bị, vật tư, phương tiện và công cụ | Máy quét, thiết bị đầu cuối, vật tư thay thế |
| Finance | Khả năng thanh toán khẩn cấp và nguồn ngân sách | Hạn mức mua sắm khẩn cấp, tiền mặt |
| Utilities | Điện, nước, làm mát, nhiên liệu và kết nối | Nguồn điện dự phòng, đường truyền thay thế |
| Knowledge | Hướng dẫn, bí quyết, quyền truy cập và tri thức vận hành | Runbook, sơ đồ kiến trúc, tài liệu cấu hình |

### 8.1. Xác định số lượng và mức năng lực

Không chỉ hỏi “cần bao nhiêu người” mà cần xác định kỹ năng, ca trực, thời gian sẵn sàng và khả năng thay thế. Một hoạt động có thể cần hai người có quyền phê duyệt độc lập; nếu chỉ một người có thể thực hiện, đây là điểm phụ thuộc cần xử lý.

### 8.2. Xác định nguồn lực dùng chung

Nhiều hoạt động có thể phụ thuộc cùng một đội ngũ, nền tảng hoặc nhà cung cấp. Khi xảy ra sự cố diện rộng, các hoạt động có thể tranh chấp cùng nguồn lực phục hồi. BIA cần ghi nhận nguồn lực dùng chung và xác định ưu tiên khi năng lực không đủ cho tất cả.

### 8.3. Nguồn lực thay thế và thời gian huy động

Ghi rõ nguồn lực thay thế có sẵn hay cần mua/thuê, thời gian huy động, điều kiện hợp đồng và giới hạn năng lực. Không nên coi một nhà cung cấp dự phòng là khả dụng nếu chưa có hợp đồng, quyền truy cập, dữ liệu hoặc kiểm thử chuyển đổi.

## 9. Phân tích phụ thuộc và chuỗi hoạt động

Một hoạt động nghiệp vụ thường phụ thuộc vào nhiều hoạt động khác. Khôi phục sai thứ tự có thể khiến hệ thống sẵn sàng nhưng quy trình vẫn không thể vận hành.

### 9.1. Các loại phụ thuộc

- Phụ thuộc nội bộ: bộ phận, quy trình, phê duyệt hoặc dữ liệu do đơn vị khác cung cấp.
- Phụ thuộc công nghệ: ứng dụng, hạ tầng, danh tính, mạng, database, API.
- Phụ thuộc con người: chuyên gia, người có quyền phê duyệt, nhân sự trực.
- Phụ thuộc địa điểm và tiện ích: văn phòng, trung tâm dữ liệu, điện, viễn thông.
- Phụ thuộc nhà cung cấp: cloud, SaaS, thanh toán, logistics, hỗ trợ kỹ thuật.
- Phụ thuộc dữ liệu: dữ liệu chủ, danh mục, bản ghi giao dịch và nguồn bên ngoài.
- Phụ thuộc vật lý: thiết bị, kho, vận chuyển và vật tư.

### 9.2. Dependency mapping

Với mỗi hoạt động, ghi nhận đầu vào, đầu ra, upstream dependency, downstream consumer, owner, mức độ cần thiết và thời gian huy động. Có thể biểu diễn bằng sơ đồ để thấy chuỗi khôi phục.

```mermaid
flowchart LR
    A[Danh tính và xác thực] --> B[Ứng dụng nghiệp vụ]
    C[Mạng và hạ tầng] --> B
    D[Cơ sở dữ liệu] --> B
    B --> E[Xử lý giao dịch]
    E --> F[Đối soát]
    G[Nhà cung cấp thanh toán] --> E
    H[Nhân sự vận hành] --> E
    F --> I[Báo cáo và kế toán]
```

Sơ đồ chỉ là ví dụ đơn giản. Thực tế cần ghi cả quan hệ dự phòng, phụ thuộc vòng, điểm lỗi đơn và các phương án làm việc khi một dependency chưa phục hồi.

### 9.3. Phụ thuộc nhà cung cấp

Đối với dịch vụ bên thứ ba, cần xác định SLA, thời gian thông báo, RTO/RPO của nhà cung cấp, subprocessor, địa điểm xử lý, phương án dự phòng và quyền nhận hỗ trợ. Mục tiêu của tổ chức không thể đạt nếu nhà cung cấp có thời gian phục hồi dài hơn mức gián đoạn tối đa mà tổ chức có thể chấp nhận, trừ khi có phương án bù trừ.

### 9.4. Phụ thuộc vòng và điểm lỗi đơn

Ví dụ, hệ thống phục hồi cần IAM hoạt động, nhưng IAM lại cần hạ tầng của hệ thống đang phục hồi. Đây là phụ thuộc vòng cần được giải quyết bằng tài khoản khẩn cấp, cơ chế truy cập độc lập hoặc thứ tự phục hồi riêng. BIA cần làm rõ các dependency có thể cản trở chính quá trình phục hồi.

## 10. Ưu tiên hoạt động và trình tự phục hồi

Không phải mọi hoạt động có thể được phục hồi cùng lúc. Tổ chức cần xác định thứ tự ưu tiên dựa trên tác động, MTPD, phụ thuộc, mức dịch vụ tối thiểu và năng lực thực tế.

### 10.1. Nguyên tắc ưu tiên

- Ưu tiên hoạt động có tác động nghiêm trọng và tăng nhanh theo thời gian.
- Đáp ứng nghĩa vụ pháp lý, an toàn con người và dịch vụ thiết yếu.
- Khôi phục các dependency cần thiết trước hoặc song song với hoạt động chính.
- Xem xét hoạt động hỗ trợ nhiều dịch vụ khác.
- Cân bằng nhu cầu khách hàng, tài chính, vận hành và uy tín.
- Xác định mức MBCO để cung cấp dịch vụ từng phần khi chưa thể phục hồi đầy đủ.
- Kiểm tra khả năng dùng nguồn lực chung và xung đột lịch phục hồi.

### 10.2. Không chỉ xếp hạng theo doanh thu

Một hoạt động không tạo doanh thu trực tiếp vẫn có thể thiết yếu vì hỗ trợ tuân thủ, an toàn, định danh, dữ liệu hoặc khả năng vận hành của nhiều dịch vụ. Cần đánh giá tác động tổng thể và dependency thay vì chỉ dùng doanh thu làm thước đo.

### 10.3. Ví dụ ma trận ưu tiên

| Hoạt động | MTPD | RTO mục tiêu | Dependency trọng yếu | Ưu tiên minh họa |
|---|---:|---:|---|---|
| Xác thực và định tuyến giao dịch | 8 giờ | 3 giờ | IAM, mạng, database, nhà cung cấp thanh toán | 1 |
| Đối soát giao dịch | 24 giờ | 8 giờ | Dữ liệu giao dịch, nhân sự tài chính | 2 |
| Hỗ trợ khách hàng | 24 giờ | 8 giờ | CRM, kênh liên lạc, nhân sự | 3 |
| Báo cáo quản trị định kỳ | 5 ngày | 2 ngày | Data warehouse, dữ liệu tài chính | 4 |

Thứ tự này chỉ minh họa và cần kiểm tra dependency. Nếu IAM là điều kiện để giao dịch hoạt động, năng lực IAM phải được khôi phục trước hoặc song song dù nó không được liệt kê như một hoạt động tạo doanh thu.

### 10.4. Phân biệt ưu tiên nghiệp vụ với thứ tự khôi phục kỹ thuật

Business owner xác định hoạt động cần được khôi phục và mức dịch vụ. IT/DR team chuyển nhu cầu đó thành thứ tự khôi phục hạ tầng, ứng dụng và dữ liệu. Hai thứ tự phải được đối chiếu; một hệ thống có thể cần khởi động sớm để hỗ trợ hoạt động khác, dù bản thân hệ thống chưa cung cấp dịch vụ cuối cùng.

## 11. Thu thập dữ liệu BIA

Chất lượng BIA phụ thuộc vào câu hỏi phù hợp, người cung cấp thông tin và cách xác minh. Không nên gửi một biểu mẫu dài mà không giải thích mục đích hoặc thuật ngữ.

### 11.1. Phương pháp thu thập

| Phương pháp | Khi phù hợp | Ưu điểm | Hạn chế |
|---|---|---|---|
| Questionnaire | Nhiều đơn vị, cần dữ liệu có cấu trúc | Dễ tổng hợp và so sánh | Dễ hiểu sai thuật ngữ hoặc trả lời qua loa |
| Interview | Hoạt động phức tạp hoặc có nhiều phụ thuộc | Khai thác bối cảnh và giả định | Tốn thời gian, phụ thuộc người phỏng vấn |
| Workshop | Nhiều đơn vị cùng tham gia một chuỗi hoạt động | Làm rõ xung đột và dependency | Cần điều phối tốt và chuẩn bị dữ liệu |
| Document review | Có hợp đồng, SLA, quy trình và số liệu vận hành | Cung cấp bằng chứng đã tồn tại | Tài liệu có thể cũ hoặc không phản ánh thực tế |
| Data analysis | Có log, transaction volume, ticket, tài chính | Hỗ trợ định lượng | Dữ liệu có thể thiếu, sai hoặc không đại diện |
| Scenario discussion | Cần kiểm tra giả định trong kịch bản gián đoạn | Làm rõ phương án và giới hạn | Không thay thế kiểm thử thực tế |

### 11.2. Người cần tham gia

- Business owner và process owner.
- Product/service owner.
- IT, architecture, operations và application owner.
- Information Security, risk và GRC.
- HR và quản lý nhân sự chủ chốt.
- Procurement, vendor manager và legal.
- Finance, customer operations và compliance.
- Đại diện cơ sở, an toàn và quản lý địa điểm khi liên quan.

### 11.3. Câu hỏi BIA cốt lõi

1. Hoạt động tạo ra sản phẩm hoặc đầu ra gì?
2. Ai là khách hàng hoặc bên nhận đầu ra?
3. Khối lượng và thời điểm cao điểm là gì?
4. Điều gì xảy ra nếu hoạt động ngừng trong 2 giờ, 8 giờ, 1 ngày, 3 ngày hoặc lâu hơn?
5. Tác động nào xuất hiện đầu tiên và tác động nào tích lũy theo thời gian?
6. Thời điểm nào tác động vượt mức chấp nhận?
7. Mức hoạt động tối thiểu nào cần duy trì?
8. Bao lâu phải khôi phục hoạt động và dữ liệu đến mức nào?
9. Cần những người, kỹ năng, hệ thống, dữ liệu, địa điểm và nhà cung cấp nào?
10. Phụ thuộc nào không có phương án thay thế?
11. Có thể thực hiện thủ công hoặc dùng phương án tạm thời trong bao lâu?
12. Ai có thẩm quyền xác nhận kết quả và chấp nhận giả định?

### 11.4. Định nghĩa đơn vị đo

Tác động tài chính cần ghi đơn vị tiền tệ, cách tính và khoảng thời gian. Khối lượng giao dịch cần ghi số lượng/giờ hoặc số lượng/ngày. Tác động khách hàng cần ghi số lượng, phân khúc và mức độ ảnh hưởng. Các đơn vị đo thống nhất giúp so sánh giữa các hoạt động và tránh kết luận dựa trên mô tả mơ hồ.

## 12. Xác minh, phân tích và chuẩn hóa kết quả

Sau thu thập, nhóm BIA cần kiểm tra tính đầy đủ, nhất quán và hợp lý của dữ liệu. Các giá trị do owner ước lượng cần được ghi rõ là estimate và có cơ sở.

### 12.1. Kiểm tra chéo

- So sánh số liệu khối lượng với hệ thống giao dịch hoặc báo cáo vận hành.
- Đối chiếu RTO đề xuất với MTPD và SLA của nhà cung cấp.
- Kiểm tra RPO với kiến trúc backup, replication và yêu cầu toàn vẹn dữ liệu.
- Đối chiếu nhân sự với lịch trực, kỹ năng và khả năng thay thế.
- So sánh danh sách ứng dụng với CMDB và dependency map.
- Kiểm tra hợp đồng, nghĩa vụ và thời hạn với Legal/Compliance.
- Đối chiếu kết quả với các sự cố hoặc diễn tập đã xảy ra.

### 12.2. Xử lý dữ liệu mâu thuẫn

Nếu business owner yêu cầu RTO 1 giờ nhưng hệ thống hiện tại cần 12 giờ để phục hồi, không nên tự chọn một giá trị. Ghi nhận nhu cầu, năng lực hiện tại, khoảng trống và quyết định cần có. Mục tiêu nghiệp vụ và năng lực kỹ thuật là hai thông tin khác nhau; khoảng cách giữa chúng là đầu vào cho chiến lược và kế hoạch đầu tư.

### 12.3. Phân biệt dữ liệu hiện tại và mục tiêu

Ghi riêng trạng thái năng lực hiện tại (as-is) và nhu cầu phục hồi mục tiêu (to-be). Ví dụ, backup hiện chạy mỗi 24 giờ nhưng business yêu cầu RPO 1 giờ. Đây là một gap cần xử lý, không được ghi RPO hiện tại là 1 giờ chỉ vì đó là mục tiêu mong muốn.

### 12.4. Xác định mức tin cậy

Có thể phân loại thông tin theo mức độ bằng chứng: đã xác minh từ hệ thống/hợp đồng, được owner xác nhận, ước lượng có căn cứ hoặc giả định chưa kiểm chứng. Những thông tin có ảnh hưởng lớn đến RTO/RPO hoặc ưu tiên cần được ưu tiên xác minh.

## 13. Kết quả và hồ sơ BIA

Kết quả BIA cần đủ rõ để hỗ trợ quyết định và có thể được sử dụng trong BCP, DRP, quản lý rủi ro và kế hoạch đầu tư.

### 13.1. Các trường dữ liệu trong BIA record

| Trường | Nội dung |
|---|---|
| BIA ID / version | Mã và phiên bản hồ sơ |
| Product / service | Sản phẩm hoặc dịch vụ được hỗ trợ |
| Business activity | Hoạt động được đánh giá |
| Business owner | Người chịu trách nhiệm |
| Description / output | Mô tả và đầu ra hoạt động |
| Customers / obligations | Khách hàng, đối tác và nghĩa vụ liên quan |
| Operating hours / peak periods | Giờ hoạt động và thời điểm cao điểm |
| Impact categories | Nhóm tác động và tiêu chí |
| Impact over time | Tác động tại các mốc gián đoạn |
| MTPD / MAO | Thời gian gián đoạn tối đa có thể chấp nhận |
| RTO | Thời gian phục hồi mục tiêu |
| RPO | Mức mất dữ liệu tối đa có thể chấp nhận |
| MBCO | Mức dịch vụ tối thiểu cần duy trì |
| Required resources | Con người, địa điểm, công nghệ, dữ liệu và nhà cung cấp |
| Dependencies | Hoạt động và nguồn lực phụ thuộc |
| Workaround | Phương án tạm thời và giới hạn |
| Current capability | Năng lực hiện tại và bằng chứng |
| Gaps / actions | Khoảng trống và hành động cải thiện |
| Assumptions / constraints | Giả định, giới hạn và mức tin cậy |
| Approval / review date | Người phê duyệt và ngày rà soát |

### 13.2. BIA report

Báo cáo tổng hợp thường gồm:

- Mục tiêu, phạm vi, phương pháp và tiêu chí đánh giá.
- Danh sách sản phẩm, dịch vụ và hoạt động trọng yếu.
- Bảng tác động theo thời gian.
- MTPD/MAO, RTO, RPO và MBCO đã được phê duyệt.
- Nguồn lực và phụ thuộc trọng yếu.
- Thứ tự ưu tiên và các giả định.
- Khoảng trống giữa nhu cầu và năng lực hiện tại.
- Rủi ro, quyết định và hành động cần thực hiện.
- Người xác nhận, người phê duyệt và lịch rà soát.

### 13.3. Bản đồ phụ thuộc

Bản đồ cần cho thấy hoạt động phụ thuộc vào hệ thống, dữ liệu, người, địa điểm, nhà cung cấp và hoạt động nào. Có thể dùng sơ đồ, bảng quan hệ hoặc dependency register. Cần xác định owner và mức độ quan trọng của từng phụ thuộc.

### 13.4. Kế hoạch hành động

Khoảng trống cần chuyển thành action có owner, deadline, ưu tiên, nguồn lực, bằng chứng hoàn thành và cơ chế theo dõi. Ví dụ: bổ sung đường truyền dự phòng, cải thiện RPO, huấn luyện người thay thế, ký SLA với nhà cung cấp hoặc kiểm thử phương án làm việc thủ công.

## 14. Liên kết BIA với BCP và Disaster Recovery

BIA cung cấp yêu cầu nghiệp vụ; BCP và DRP mô tả cách đáp ứng yêu cầu đó trong sự cố.

| Đầu ra BIA | Sử dụng trong BCP | Sử dụng trong DRP |
|---|---|---|
| Hoạt động ưu tiên | Xác định dịch vụ cần duy trì và thứ tự ứng phó | Xác định ứng dụng/hạ tầng cần phục hồi |
| MTPD / MAO | Xác định giới hạn thời gian gián đoạn | Kiểm tra mục tiêu phục hồi có đủ sớm không |
| RTO | Đặt mục tiêu khôi phục hoạt động | Thiết kế trình tự và năng lực phục hồi công nghệ |
| RPO | Xác định mức mất dữ liệu chấp nhận được | Thiết kế backup, replication và restore |
| MBCO | Xác định dịch vụ tối thiểu và phương án tạm thời | Xác định cấu hình/năng lực tối thiểu cần cung cấp |
| Required resources | Xác định nhân sự, địa điểm, nhà cung cấp và vật tư | Xác định hạ tầng, dữ liệu, công cụ và kỹ năng kỹ thuật |
| Dependencies | Lập trình tự và điều phối giữa đơn vị | Xác định thứ tự phục hồi các thành phần |
| Gaps / actions | Xây dựng phương án liên tục và cải tiến | Đầu tư dự phòng, backup, recovery và kiểm thử |

Nếu BIA cho thấy hoạt động cần phục hồi trong 4 giờ nhưng DRP đặt mục tiêu 12 giờ, tổ chức cần xử lý khoảng cách. Có thể cải thiện năng lực kỹ thuật, thay đổi MBCO, xây dựng workaround hoặc xem xét lại nhu cầu dựa trên dữ liệu. Không nên đơn giản sửa RTO trong báo cáo để khớp với năng lực hiện tại.

## 15. Ví dụ thực tế: BIA cho dịch vụ thanh toán trực tuyến

Một doanh nghiệp cung cấp dịch vụ thanh toán trực tuyến cho khách hàng và đối tác. Các hoạt động chính gồm xác thực giao dịch, định tuyến thanh toán, đối soát, hỗ trợ khách hàng và báo cáo tài chính. Dịch vụ phụ thuộc vào IAM, cloud platform, database, mạng, nhà cung cấp thanh toán và đội ngũ vận hành.

### 15.1. Xác định hoạt động

| Hoạt động | Đầu ra | Owner |
|---|---|---|
| Xác thực và định tuyến giao dịch | Giao dịch được xác thực và chuyển đến bên xử lý | Payment operations owner |
| Đối soát | Số liệu giao dịch được so khớp và xử lý sai lệch | Finance operations owner |
| Hỗ trợ khách hàng | Yêu cầu và khiếu nại được tiếp nhận | Customer service owner |
| Báo cáo tài chính | Báo cáo giao dịch và số liệu quản trị | Finance owner |

### 15.2. Đánh giá tác động theo thời gian

Các giá trị sau chỉ minh họa cách tổ chức ghi nhận tác động; cần được xác minh bằng dữ liệu thực tế và nghĩa vụ hợp đồng.

| Thời gian gián đoạn | Tác động chính |
|---|---|
| Dưới 2 giờ | Một phần giao dịch bị trì hoãn; có thể dùng kênh hỗ trợ thay thế |
| 2–8 giờ | Tồn đọng tăng, khách hàng không hoàn tất giao dịch, áp lực hỗ trợ tăng |
| 8–24 giờ | Đối tác có thể không đạt SLA, khiếu nại tăng và đối soát bị chậm |
| 1–3 ngày | Tác động tài chính và uy tín đáng kể, nguy cơ vi phạm nghĩa vụ tăng |
| Trên 3 ngày | Có thể không duy trì được dịch vụ và quan hệ với đối tác bị ảnh hưởng nghiêm trọng |

### 15.3. Mục tiêu phục hồi

| Hoạt động | MTPD | RTO | RPO | MBCO minh họa |
|---|---:|---:|---:|---|
| Xác thực/định tuyến giao dịch | 8 giờ | 3 giờ | 15 phút | Xử lý các giao dịch thiết yếu của nhóm khách hàng hiện hữu |
| Đối soát | 24 giờ | 8 giờ | 1 giờ | Tiếp tục đối soát các giao dịch đã ghi nhận và xử lý ngoại lệ trọng yếu |
| Hỗ trợ khách hàng | 24 giờ | 8 giờ | 4 giờ | Duy trì kênh tiếp nhận sự cố và yêu cầu khẩn cấp |
| Báo cáo tài chính | 5 ngày | 2 ngày | 24 giờ | Cung cấp báo cáo tối thiểu cho quyết định và nghĩa vụ gần hạn |

### 15.4. Phân tích phụ thuộc

Hoạt động giao dịch phụ thuộc vào IAM, mạng, database và nhà cung cấp thanh toán. Đối soát phụ thuộc dữ liệu giao dịch và nhân sự tài chính. Hỗ trợ khách hàng phụ thuộc CRM, kênh liên lạc và thông tin trạng thái dịch vụ. Nếu CRM chưa phục hồi, nhóm hỗ trợ có thể dùng danh sách liên hệ và biểu mẫu tạm thời, nhưng workaround cần giới hạn dữ liệu và có quy trình đồng bộ sau khi hệ thống trở lại.

### 15.5. Khoảng trống và hành động

Giả sử năng lực hiện tại chỉ có thể phục hồi database trong 6 giờ, trong khi RTO nghiệp vụ của giao dịch là 3 giờ. Đây là khoảng trống cần được xử lý. Các phương án có thể gồm cải thiện replication, tối ưu quy trình failover, duy trì môi trường dự phòng hoặc thiết kế MBCO với năng lực xử lý từng phần. Mỗi phương án cần được đánh giá về chi phí, rủi ro và khả năng kiểm thử.

## 16. Governance, vai trò và trách nhiệm

BIA cần có sự tham gia của nghiệp vụ và các chức năng hỗ trợ. Business owner chịu trách nhiệm về tác động và nhu cầu; IT không nên tự quyết định mức độ quan trọng nghiệp vụ thay cho đơn vị sử dụng.

| Vai trò | Trách nhiệm |
|---|---|
| Executive sponsor | Bảo trợ chương trình, giải quyết xung đột ưu tiên và phê duyệt kết quả ở cấp phù hợp |
| Business continuity manager | Quản lý phương pháp, lịch, hướng dẫn, tổng hợp và duy trì BIA |
| Business owner | Xác định hoạt động, tác động, MTPD, MBCO và xác nhận kết quả |
| Process owner | Mô tả quy trình, đầu vào, đầu ra, khối lượng và phụ thuộc |
| IT / application owner | Xác định hệ thống, dữ liệu, năng lực kỹ thuật, RTO/RPO khả thi và khoảng trống |
| Information Security | Tham vấn kịch bản an ninh mạng, bảo vệ dữ liệu và kiểm soát phục hồi |
| Risk / GRC | Liên kết BIA với risk register, appetite, quyết định và action |
| Procurement / vendor manager | Cung cấp thông tin nhà cung cấp, hợp đồng và SLA |
| HR / Facilities | Xác định nhân sự, địa điểm, kỹ năng và nguồn lực vật lý |
| Legal / Compliance | Xác định nghĩa vụ, thời hạn và yêu cầu chuyên ngành |
| Internal Audit / Assurance | Đánh giá độc lập phương pháp và bằng chứng theo mandate |

### 16.1. Ma trận RACI tham khảo

| Hoạt động | Executive sponsor | BC manager | Business owner | IT / Security | GRC / Legal |
|---|---|---|---|---|---|
| Phê duyệt phạm vi và phương pháp | A | R | C | C | C |
| Xác định sản phẩm và hoạt động | I | C | A/R | C | I |
| Đánh giá tác động | I | C | A/R | C | C |
| Đề xuất MTPD/MBCO | I | C | A/R | C | C |
| Xác định RTO/RPO và năng lực kỹ thuật | I | C | C | A/R | I |
| Phân tích phụ thuộc | I | R | A/R | R/C | C |
| Xác minh và thách thức giả định | I | A/R | R | R/C | C |
| Phê duyệt BIA | A theo thẩm quyền | R | R | C | C |
| Theo dõi action cải thiện | I | R | A theo nghiệp vụ | R theo action | C |

R là người thực hiện (Responsible), A là người chịu trách nhiệm cuối cùng (Accountable), C là người được tham vấn (Consulted), I là người được thông báo (Informed). RACI cần được điều chỉnh theo cơ cấu tổ chức; mỗi kết quả cần có một owner xác nhận rõ ràng.

## 17. Quản lý dữ liệu, bằng chứng và phiên bản BIA

Hồ sơ BIA có thể chứa thông tin nhạy cảm về quy trình, khách hàng, hệ thống, năng lực dự phòng và điểm yếu phục hồi. Cần quản lý như một tài sản thông tin có kiểm soát.

### 17.1. Bằng chứng hỗ trợ

- Báo cáo khối lượng giao dịch và số liệu vận hành.
- SLA, hợp đồng và cam kết với khách hàng/đối tác.
- Danh mục sản phẩm, dịch vụ, hoạt động và tài sản.
- Sơ đồ quy trình, kiến trúc, luồng dữ liệu và dependency map.
- Lịch trực, ma trận kỹ năng và danh sách nhân sự thay thế.
- Kết quả backup/restore, DR test và continuity exercise.
- Lịch sử incident, downtime và tổn thất thực tế.
- Biên bản workshop, phỏng vấn và phê duyệt của owner.

### 17.2. Metadata cần lưu

| Metadata | Nội dung |
|---|---|
| BIA ID / version | Mã và phiên bản |
| Scope / period | Phạm vi và kỳ đánh giá |
| Activity / service ID | Định danh hoạt động/dịch vụ |
| Owner / contributors | Người chịu trách nhiệm và người cung cấp thông tin |
| Data source | Nguồn dữ liệu và phương pháp thu thập |
| Assumptions | Giả định và giới hạn |
| Validation status | Trạng thái xác minh |
| Approval | Người phê duyệt và thời điểm |
| Review trigger / date | Ngày hoặc sự kiện cần rà soát |
| Repository / access | Vị trí lưu và quyền truy cập |

### 17.3. Quản lý phiên bản

Không ghi đè lịch sử khi RTO, RPO, MTPD hoặc phạm vi thay đổi. Lưu phiên bản trước, giá trị mới, lý do, người đề xuất, người phê duyệt và ngày hiệu lực. Điều này giúp xác định kế hoạch nào có hiệu lực tại thời điểm xảy ra sự cố.

### 17.4. Bảo vệ và lưu giữ

Phân quyền theo vai trò và nhu cầu biết, bảo vệ dữ liệu khi lưu/truyền, ghi audit trail và xác định thời hạn lưu theo chính sách. Khi chia sẻ với nhà cung cấp hoặc khách hàng, chỉ cung cấp phần cần thiết và được phê duyệt.

## 18. Duy trì và rà soát BIA

BIA là hồ sơ sống. Một kết quả chính xác tại thời điểm đánh giá có thể trở nên lỗi thời khi sản phẩm, quy trình, nhà cung cấp hoặc kiến trúc thay đổi.

### 18.1. Chu kỳ rà soát

Tổ chức cần xác định chu kỳ tối thiểu dựa trên mức độ trọng yếu và chính sách. Hoạt động trọng yếu hoặc có thay đổi nhanh cần được rà soát thường xuyên hơn. Không nên coi việc gửi biểu mẫu hằng năm là đủ nếu đã xảy ra thay đổi lớn giữa các kỳ.

### 18.2. Trigger rà soát ngoài lịch

- Ra mắt sản phẩm/dịch vụ hoặc thay đổi mô hình kinh doanh.
- Thay đổi quy trình, khối lượng, giờ hoạt động hoặc nhóm khách hàng.
- Chuyển đổi hệ thống, cloud, data center hoặc kiến trúc.
- Thay đổi nhà cung cấp, subprocessor hoặc SLA.
- Mở rộng địa điểm, vùng hoạt động hoặc thị trường.
- Thay đổi nhân sự chủ chốt hoặc kỹ năng cần thiết.
- Sự cố, diễn tập hoặc phục hồi cho thấy giả định không đúng.
- Thay đổi pháp luật, hợp đồng hoặc nghĩa vụ.
- Kết quả risk assessment làm thay đổi kịch bản gián đoạn.

### 18.3. Liên kết với change management

Các thay đổi có thể ảnh hưởng BIA cần được nhận diện trong quy trình quản lý thay đổi. Khi thay đổi được phê duyệt, xác định liệu BIA, dependency map, BCP và DRP có cần cập nhật hay không. Owner cần xác nhận cập nhật đã hoàn tất trước khi đóng thay đổi trọng yếu.

### 18.4. Bài học từ sự cố và diễn tập

Sau sự cố hoặc diễn tập, so sánh thời gian phục hồi thực tế với RTO, mức mất dữ liệu với RPO và dịch vụ thực tế với MBCO. Nếu kết quả không đạt, cần xem lại giả định, nguồn lực, dependency và tính khả thi của mục tiêu. Không nên chỉ cập nhật số liệu mà không phân tích nguyên nhân.

## 19. Khoảng trống BIA và kế hoạch cải thiện

Một BIA có giá trị khi phát hiện được khoảng cách giữa nhu cầu nghiệp vụ và năng lực hiện tại. Khoảng trống cần được chuyển thành quyết định và hành động có thể theo dõi.

| Khoảng trống | Hệ quả | Hành động có thể xem xét |
|---|---|---|
| RTO nghiệp vụ ngắn hơn năng lực phục hồi | Hoạt động có thể vượt MTPD | Tăng dự phòng, tối ưu recovery, xây workaround hoặc thay đổi kiến trúc |
| RPO yêu cầu tốt hơn backup hiện có | Mất dữ liệu vượt mức chấp nhận | Tăng tần suất backup, replication hoặc transaction logging |
| Không có nhân sự thay thế | Phục hồi phụ thuộc một cá nhân | Đào tạo chéo, runbook, phân quyền dự phòng |
| Nhà cung cấp có RTO dài hơn nhu cầu | Không đạt mục tiêu phụ thuộc | Đàm phán SLA, dự phòng, multi-provider hoặc phương án thay thế |
| Không có dữ liệu về dependency | Thứ tự phục hồi sai | Lập dependency map và xác minh với owner |
| Workaround chưa kiểm thử | Phương án tạm thời có thể thất bại | Diễn tập và đo năng lực thực tế |
| MBCO không rõ | Các nhóm hiểu khác nhau về dịch vụ tối thiểu | Định nghĩa đầu ra, năng lực và tiêu chí chấp nhận |

Mỗi action cần có owner, mức ưu tiên, deadline, nguồn lực, tiêu chí hoàn thành và bằng chứng. Risk owner cần đánh giá residual risk trong thời gian khoảng trống chưa được xử lý.

## 20. Chỉ số đánh giá chất lượng BIA

Chỉ số nên đo độ bao phủ, chất lượng dữ liệu, khả năng phê duyệt và mức độ chuyển kết quả thành cải thiện.

| Chỉ số | Cách hiểu | Ý nghĩa quản trị |
|---|---|---|
| BIA coverage | Tỷ lệ hoạt động/dịch vụ thuộc phạm vi đã được đánh giá | Đo độ bao phủ |
| Owner validation rate | Tỷ lệ hồ sơ đã được business owner xác nhận | Đo trách nhiệm và độ tin cậy |
| Dependency mapping coverage | Tỷ lệ hoạt động có phụ thuộc trọng yếu được ghi nhận | Phát hiện điểm mù |
| BIA freshness | Tỷ lệ hồ sơ còn trong chu kỳ hoặc đã được cập nhật theo trigger | Đo mức độ cập nhật |
| Recovery objective feasibility | Tỷ lệ RTO/RPO có năng lực và bằng chứng hỗ trợ | Đo tính khả thi |
| Critical gap closure rate | Tỷ lệ khoảng trống trọng yếu đã được xử lý | Theo dõi cải thiện |
| Exercise objective achievement | Tỷ lệ mục tiêu phục hồi đạt trong diễn tập | Kiểm tra khả năng thực thi |
| Actual recovery variance | Chênh lệch giữa thời gian thực tế và RTO | Phát hiện mục tiêu không đạt |
| Supplier dependency coverage | Tỷ lệ phụ thuộc nhà cung cấp trọng yếu được đánh giá | Theo dõi rủi ro bên thứ ba |

### 20.1. Công thức minh họa

Giả sử tổ chức xác định có 80 hoạt động thuộc phạm vi BIA. Có 72 hoạt động đã được đánh giá và xác nhận bởi owner.

\[
\text{BIA coverage} = \frac{72}{80} \times 100\% = 90\%
\]

Chỉ số coverage cần đọc cùng chất lượng dữ liệu, độ mới, dependency mapping và khả năng đạt mục tiêu phục hồi. Một hồ sơ được đánh dấu hoàn thành nhưng chưa được owner xác nhận không nên được tính giống hồ sơ đã xác minh.

## 21. Sai lầm thường gặp

- **Bắt đầu từ danh sách hệ thống:** bỏ sót hoạt động nghiệp vụ, con người và phụ thuộc phi công nghệ.
- **Chỉ đánh giá tác động tài chính:** bỏ qua khách hàng, pháp lý, an toàn, dữ liệu và uy tín.
- **Không phân tích theo thời gian:** không thấy thời điểm tác động vượt ngưỡng.
- **Nhầm RTO với MTPD:** đặt mục tiêu phục hồi bằng hoặc dài hơn giới hạn chịu đựng.
- **Nhầm RTO với RPO:** không phân biệt thời gian phục hồi và mức mất dữ liệu.
- **Đặt RTO theo khả năng hiện tại:** che giấu khoảng cách giữa nhu cầu và năng lực.
- **Không xác định MBCO:** các nhóm không biết cần cung cấp mức dịch vụ nào trong giai đoạn đầu.
- **Bỏ qua mùa vụ:** đánh giá thấp tác động trong kỳ cao điểm.
- **Không lập dependency map:** phục hồi hệ thống nhưng thiếu dữ liệu, nhân sự hoặc nhà cung cấp.
- **Dựa hoàn toàn vào ước lượng:** không kiểm tra số liệu, SLA và lịch sử sự cố.
- **Không ghi giả định:** kết quả có vẻ chính xác nhưng phụ thuộc vào điều kiện chưa được xác minh.
- **Đồng nhất criticality của tài sản với ưu tiên nghiệp vụ:** bỏ qua hoạt động và phụ thuộc liên quan.
- **Không chuyển gap thành action:** BIA chỉ dừng ở báo cáo mà không cải thiện khả năng phục hồi.
- **Không cập nhật khi thay đổi:** mục tiêu và phụ thuộc không còn phản ánh hoạt động thực tế.

## 22. Tự kiểm tra chất lượng BIA

Khi rà soát một hồ sơ BIA, hãy tự hỏi:

- Phạm vi có bao gồm sản phẩm, dịch vụ và hoạt động tạo ra đầu ra không?
- Business owner và process owner đã được xác định chưa?
- Tác động được đánh giá theo nhiều mốc thời gian chưa?
- Có xét tài chính, khách hàng, pháp lý, vận hành, dữ liệu, con người và uy tín không?
- Mùa vụ, giờ cao điểm và nghĩa vụ theo thời hạn đã được xem xét chưa?
- MTPD/MAO, RTO, RPO và MBCO đã được định nghĩa và phân biệt rõ chưa?
- RTO có ngắn hơn MTPD và được hỗ trợ bởi năng lực thực tế không?
- RPO có phù hợp với backup/replication và nhu cầu dữ liệu không?
- Nguồn lực con người, địa điểm, công nghệ, thông tin và nhà cung cấp đã được xác định chưa?
- Dependency map có bao gồm điểm lỗi đơn, phụ thuộc vòng và fourth party không?
- Population, dữ liệu và giả định đã được xác minh chưa?
- Business owner và người có thẩm quyền đã phê duyệt kết quả chưa?
- Khoảng trống đã có action, owner, deadline và bằng chứng hoàn thành chưa?
- Kết quả đã được liên kết với BCP, DRP và risk register chưa?
- Trigger và chu kỳ rà soát đã được xác định chưa?

## 23. Bài tập áp dụng

Một doanh nghiệp cung cấp nền tảng thương mại điện tử. Các hoạt động chính gồm tiếp nhận đơn hàng, xác thực thanh toán, quản lý kho, điều phối giao hàng và hỗ trợ khách hàng. Hệ thống phụ thuộc vào cloud provider, nhà cung cấp thanh toán, đơn vị logistics, IAM và CRM. Trong mùa cao điểm, khối lượng đơn hàng tăng gấp nhiều lần so với ngày thường. Nhóm CNTT đề xuất RTO 12 giờ cho nền tảng đơn hàng, trong khi business owner cho rằng gián đoạn quá 4 giờ sẽ gây tác động nghiêm trọng.

Hãy thực hiện:

1. Xác định phạm vi BIA và phân rã sản phẩm/dịch vụ thành các hoạt động cần đánh giá.
2. Xác định các nhóm tác động và dữ liệu cần thu thập cho từng hoạt động.
3. Xây dựng bảng tác động theo các mốc gián đoạn, có xét mùa cao điểm.
4. Đề xuất MTPD/MAO, RTO, RPO và MBCO cho hoạt động tiếp nhận đơn hàng và thanh toán.
5. Lập dependency map giữa IAM, cloud, payment provider, kho, logistics và CRM.
6. Xác định nguồn lực tối thiểu để duy trì dịch vụ ở mức MBCO.
7. Phân tích khoảng cách giữa RTO nghiệp vụ 4 giờ và năng lực hiện tại 12 giờ.
8. Đề xuất phương án workaround, chiến lược phục hồi và action cải thiện.
9. Xác định bằng chứng cần có để owner xác nhận BIA và kiểm tra tính khả thi của mục tiêu.
10. Đề xuất trigger và chu kỳ cập nhật BIA sau khi thay đổi nhà cung cấp hoặc kiến trúc.

Một phương án tốt cần giải thích được tác động theo thời gian, không chỉ đưa ra một điểm ưu tiên. Mục tiêu phục hồi phải có căn cứ từ nhu cầu nghiệp vụ và được đối chiếu với năng lực thực tế; khoảng cách cần được ghi nhận và xử lý bằng quyết định có owner, thời hạn và bằng chứng.

Business Impact Analysis giúp tổ chức hiểu hoạt động nào cần được bảo vệ và khôi phục trước, hậu quả của gián đoạn tăng lên như thế nào và nguồn lực nào cần để duy trì mức dịch vụ chấp nhận được. Khi BIA bắt đầu từ sản phẩm, dịch vụ và hoạt động, đánh giá tác động theo thời gian, xác định rõ MTPD, RTO, RPO, MBCO, lập bản đồ phụ thuộc và được owner phê duyệt, tổ chức có thể xây dựng BCP và DRP sát với nhu cầu thực tế. Giá trị của BIA nằm ở việc biến hiểu biết về tác động thành quyết định ưu tiên, đầu tư và hành động cải thiện khả năng phục hồi có thể kiểm chứng.
