# Lựa chọn BI tập trung, tự phục vụ hoặc kết hợp

> **Chương:** Nền tảng BI  
> **Bối cảnh:** Business Intelligence (BI) giúp doanh nghiệp chuẩn hóa chỉ số, xây dựng mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và duy trì báo cáo phục vụ quyết định. Excel, Power BI, Tableau và Looker có thể hỗ trợ các cách tổ chức BI khác nhau; phần mềm không tự quyết định mô hình vận hành.

## 1. Sau bài học này, bạn có thể làm gì?

- Phân biệt BI **tập trung** (centralized), **tự phục vụ** (self-service) và **kết hợp** (hybrid) theo quyền sở hữu dữ liệu, chỉ số, báo cáo và trách nhiệm kiểm soát.
- Xác định khi nào tốc độ phân tích, tính nhất quán, bảo mật và năng lực đội ngũ khiến một mô hình phù hợp hơn mô hình khác.
- Dùng tiêu chí có trọng số để đưa ra đề xuất có thể giải thích, đồng thời nhận diện yêu cầu bắt buộc không thể đánh đổi bằng điểm số.
- Phác thảo cách phân quyền, chứng nhận dữ liệu, phát hành báo cáo và đo hiệu quả sau triển khai.

## 2. Ba mô hình tổ chức BI là gì?

Khi nói tới mô hình BI, câu hỏi trọng tâm là: **ai được chuẩn bị dữ liệu, định nghĩa chỉ số, tạo báo cáo, công bố kết quả và chịu trách nhiệm nếu số liệu sai?** Việc đặt tất cả dữ liệu trong một kho dữ liệu không tự động khiến BI trở thành tập trung; ngược lại, cho người dùng tự tạo biểu đồ cũng chưa đủ để gọi là tự phục vụ đúng nghĩa.

### 2.1. BI tập trung (centralized BI)

Một nhóm BI hoặc nhóm dữ liệu chung phụ trách phần lớn chu trình: tiếp nhận yêu cầu, kết nối và làm sạch dữ liệu, thống nhất KPI, xây dựng mô hình, phát hành dashboard và xử lý sự cố. Người dùng nghiệp vụ chủ yếu tiêu thụ báo cáo, gửi yêu cầu thay đổi và góp ý.

**Phù hợp khi:** báo cáo cần đối soát chặt chẽ, định nghĩa phải thống nhất trên toàn công ty, dữ liệu nhạy cảm, yêu cầu kiểm toán cao hoặc đội ngũ nghiệp vụ chưa đủ kỹ năng phân tích độc lập.

**Đổi lại:** yêu cầu mới đi qua hàng đợi của nhóm trung tâm. Nếu nhu cầu khám phá thay đổi từng ngày, nhóm này dễ thành điểm nghẽn và người dùng có thể quay về các file Excel riêng.

### 2.2. BI tự phục vụ (self-service BI)

Người dùng nghiệp vụ được cấp công cụ và dữ liệu có quyền truy cập phù hợp để tự đặt câu hỏi, lọc, kết hợp các trường được phép, thiết kế báo cáo và thử giả thuyết. Nhóm dữ liệu vẫn cung cấp hạ tầng, hỗ trợ kỹ thuật và các quy tắc tối thiểu.

**Phù hợp khi:** nhiều bộ phận cần phân tích khác nhau, câu hỏi biến đổi nhanh, người dùng có năng lực dữ liệu và nguồn dữ liệu đã đủ dễ hiểu, đáng tin cậy.

**Đổi lại:** nếu ai cũng tự định nghĩa doanh thu hoặc tự tạo bảng sao chép, công ty có thể xuất hiện nhiều con số cho cùng một KPI. Rủi ro còn gồm cấp quyền quá rộng, làm lộ dữ liệu, truy vấn tốn tài nguyên và không biết báo cáo nào đang được sử dụng.

**Lưu ý:** *tự phục vụ không có nghĩa là tự do truy cập dữ liệu thô, bỏ qua bảo mật hay không cần kiểm định*. Một hệ thống tự phục vụ trưởng thành vẫn cần danh mục dữ liệu, định nghĩa chung, quyền truy cập và hướng dẫn sử dụng.

### 2.3. BI kết hợp (hybrid BI)

Nhóm trung tâm quản lý các thành phần cần thống nhất như pipeline, kho dữ liệu, chất lượng, quyền truy cập và KPI cốt lõi. Các nhóm nghiệp vụ tự khám phá và xây dựng dashboard trên nguồn dữ liệu đã được quản trị. Báo cáo dùng để ra quyết định chính thức được kiểm tra và chứng nhận trước khi phổ biến rộng.

**Phù hợp khi:** doanh nghiệp vừa có báo cáo quản trị bắt buộc nhất quán vừa có nhiều nhu cầu phân tích linh hoạt, đồng thời đủ nguồn lực để phân chia vai trò rõ ràng.

**Đổi lại:** mô hình này cần quy trình phối hợp thực chất. Nếu không quy định ranh giới, nhóm trung tâm tưởng rằng nghiệp vụ chịu trách nhiệm, còn nghiệp vụ tưởng rằng trung tâm đã kiểm tra; lỗi số liệu sẽ lọt qua cả hai phía.

### 2.4. Bảng so sánh nhanh

| Khía cạnh | Tập trung | Tự phục vụ | Kết hợp |
|---|---|---|---|
| Ai xây dựng phần lớn báo cáo? | Nhóm BI trung tâm | Nhà phân tích/người dùng nghiệp vụ | Cả hai, theo loại báo cáo |
| Định nghĩa KPI | Tập trung thống nhất | Có thể phân tán nếu thiếu quy chuẩn | KPI cốt lõi do trung tâm quản lý; chỉ số cục bộ có chủ sở hữu |
| Tốc độ trả lời câu hỏi mới | Phụ thuộc hàng đợi yêu cầu | Nhanh với người dùng thành thạo | Nhanh trên dữ liệu đã được chứng nhận |
| Mức linh hoạt | Thấp đến vừa | Cao | Cao trong phạm vi có kiểm soát |
| Kiểm soát số liệu và bảo mật | Dễ thống nhất đầu mối | Cần cơ chế quản trị mạnh để giữ nhất quán | Có thể vừa kiểm soát vừa phân quyền |
| Gánh nặng đội ngũ trung tâm | Cao khi số yêu cầu tăng | Chủ yếu xây nền tảng và hỗ trợ | Xây nền tảng, định nghĩa chuẩn và kiểm định nội dung quan trọng |
| Rủi ro thường gặp | Điểm nghẽn, báo cáo chậm | KPI lệch nhau, trùng lặp, chia sẻ quá quyền | Ranh giới sở hữu mơ hồ, hai luồng phát hành không đồng bộ |

Không có mô hình nào thắng trong mọi hoàn cảnh. Một tổ chức còn có thể vận hành các mô hình khác nhau theo **loại dữ liệu và mức độ quan trọng của quyết định**, thay vì chọn một nhãn duy nhất cho toàn bộ công ty.

## 3. Cần phân tách ba tầng quyền quyết định

Trước khi chọn mô hình, hãy làm rõ ba tầng sau:

1. **Tầng dữ liệu:** ai kết nối nguồn, làm sạch, xử lý trùng, quản lý lịch cập nhật và kiểm tra chất lượng?
2. **Tầng ngữ nghĩa/chỉ số:** ai định nghĩa các trường và KPI như doanh thu thuần, khách hàng hoạt động, tỷ lệ chuyển đổi; ai phê duyệt khi công thức đổi?
3. **Tầng khai thác/báo cáo:** ai được kéo thả biểu đồ, phân tích theo lát cắt, chia sẻ với đội nhóm và xuất bản báo cáo chính thức?

Một thiết kế kết hợp điển hình:

~~~text
ERP / CRM / Web / Bảng tính nguồn
               |
        Thu thập, kiểm tra
               |
       Kho dữ liệu dùng chung
               |
   Mô hình dữ liệu + KPI chuẩn
   + chính sách truy cập
               |
       +-------+--------+
       |                |
  Báo cáo chính thức  Không gian tự phân tích
  do BI kiểm định      của phòng ban
       |                |
  Ban điều hành       Nhân sự nghiệp vụ
~~~

Hai nhánh có thể dùng chung một bộ chỉ số. Khác biệt nằm ở **quyền chỉnh sửa, mức kiểm định và phạm vi chia sẻ**. Nếu mọi người tải một bản dữ liệu xuống rồi sửa công thức riêng, lớp chuẩn hóa phía trên không còn bảo đảm rằng các báo cáo dùng cùng KPI.

## 4. Những yếu tố quyết định mô hình phù hợp

| Câu hỏi cần trả lời | Dấu hiệu nên nghiêng về mô hình nào? |
|---|---|
| Báo cáo có phục vụ tài chính, kiểm toán, tuân thủ hay cam kết với bên ngoài không? | Tăng kiểm soát tập trung với nguồn dữ liệu, KPI và phát hành chính thức. |
| Có thường xuyên xuất hiện câu hỏi mới không thể dự đoán trước? | Tăng khả năng tự phục vụ trong phạm vi dữ liệu đã cấp quyền. |
| Các bộ phận có cùng dùng một khái niệm như “doanh thu”, “khách hàng mới” không? | Cần định nghĩa chung, thường thuận lợi với tập trung hoặc kết hợp. |
| Người dùng có biết lọc đúng thời gian, tránh cộng trùng và giải thích kết quả không? | Kỹ năng thấp: bắt đầu bằng báo cáo có kiểm định và đào tạo. Kỹ năng cao: mở rộng tự phục vụ. |
| Dữ liệu đã có chủ sở hữu, lịch cập nhật và bài kiểm tra chất lượng chưa? | Chưa có: củng cố nền dữ liệu trước khi cấp quyền tự phân tích rộng. |
| Nhóm BI có đang xử lý quá nhiều yêu cầu nhỏ, lặp đi lặp lại? | Cân nhắc tự phục vụ hoặc kết hợp trên các bộ dữ liệu dùng chung. |
| Có dữ liệu cá nhân, lương, chi phí hoặc bí mật thương mại không? | Thiết kế quyền theo vai trò, phân tách dữ liệu và ghi nhận truy cập ở mọi mô hình. |
| Mỗi phòng ban có nhu cầu riêng nhưng vẫn cần số liệu tổng hợp chung? | Kết hợp thường là ứng viên tốt. |

**Thứ tự ra quyết định:** xác định các ràng buộc bắt buộc trước; sau đó mới cân đối tốc độ, chi phí, sự linh hoạt và năng lực vận hành. Ví dụ, một điểm số hấp dẫn về tốc độ không thể cho phép đưa dữ liệu lương tới người không có quyền xem.

### 4.1. Ma trận chấm điểm có trọng số

Giả sử một công ty có KPI toàn doanh nghiệp cần thống nhất, đồng thời các bộ phận muốn tự phân tích. Các bên liên quan thống nhất tiêu chí và trọng số dưới đây. Chấm mỗi mô hình từ **1 (đáp ứng kém)** đến **5 (đáp ứng tốt)**, dựa trên hiện trạng năng lực của chính công ty.

| Tiêu chí | Trọng số | Tập trung | Tự phục vụ | Kết hợp |
|---|---:|---:|---:|---:|
| Nhất quán KPI, kiểm soát và khả năng truy vết | 30% | 5 | 2 | 4 |
| Tốc độ đáp ứng câu hỏi mới | 25% | 2 | 5 | 4 |
| Khả năng linh hoạt theo phòng ban | 20% | 2 | 5 | 4 |
| Phù hợp với kỹ năng đội ngũ hiện tại | 15% | 4 | 2 | 3 |
| Dễ vận hành với nguồn lực hiện có | 10% | 4 | 2 | 3 |
| **Tổng điểm có trọng số** | **100%** | **3,40/5** | **3,35/5** | **3,75/5** |

Cách tính điểm mô hình kết hợp: **4 × 30% + 4 × 25% + 4 × 20% + 3 × 15% + 3 × 10% = 3,75**.

Ở ví dụ này, mô hình kết hợp có điểm cao nhất. Tuy nhiên, đây là **minh họa cách ra quyết định**, không phải xếp hạng phổ quát. Nếu kỹ năng phân tích của nhân viên thấp hoặc bộ KPI chưa ổn định, điểm và phương án có thể thay đổi. Ghi lại ai chấm điểm, căn cứ và các giả định để có thể xem xét lại sau một giai đoạn vận hành.

### 4.2. Điều kiện loại trừ không được bỏ qua

Một mô hình chỉ được triển khai khi đáp ứng các điều kiện bắt buộc áp dụng cho dữ liệu đó, chẳng hạn:

- **Truy cập:** người dùng chỉ nhìn thấy dữ liệu thuộc vai trò và phạm vi được cấp; cân nhắc lọc theo hàng (row-level security) và che các trường nhạy cảm.
- **Độ tin cậy:** báo cáo chính thức có nguồn, định nghĩa, người phê duyệt, thời điểm cập nhật và cách đối soát.
- **Trách nhiệm:** có người phụ trách sửa lỗi dữ liệu, xử lý yêu cầu và quyết định thay đổi công thức.
- **Tuân thủ:** quy định lưu trữ, chia sẻ và sử dụng thông tin theo chính sách nội bộ và pháp luật áp dụng.

Nếu chưa đáp ứng được, cần khắc phục hoặc thu hẹp phạm vi triển khai; không dùng tổng điểm để bỏ qua điều kiện loại trừ.

## 5. Ví dụ xuyên suốt: doanh thu của doanh nghiệp bán lẻ

Giả sử chuỗi bán lẻ có 12 cửa hàng. Ban điều hành cần **doanh thu thuần toàn chuỗi** hằng tháng; tài chính cần đối soát; marketing muốn tự lọc theo chiến dịch, nhóm khách hàng và cửa hàng. Nguồn dữ liệu đến từ hệ thống đơn hàng và hoàn tiền.

Trong một kỳ mẫu, dữ liệu đã làm sạch cho thấy:

- Giá trị hàng **đã giao thành công**, trước giảm giá, chưa gồm VAT: **900 triệu đồng**.
- Giảm giá ghi nhận cho các đơn đã giao: **30 triệu đồng**.
- Hoàn tiền liên quan tới các đơn đã giao: **20 triệu đồng**.
- Các đơn hủy chưa giao không nằm trong 900 triệu đồng ban đầu.

Doanh thu thuần theo **quy ước phân tích của ví dụ** là **900 − 30 − 20 = 850 triệu đồng**. Trong hoạt động thực tế, định nghĩa cần được tài chính và các bên liên quan chấp thuận, bao gồm quy tắc ghi nhận theo ngày, xử lý trả hàng nhiều kỳ, VAT và đối soát sổ kế toán. Không mặc định mọi doanh nghiệp đều dùng chính công thức minh họa này.

Ba cách tổ chức dẫn đến trải nghiệm khác nhau:

| Mô hình | Cách thực hiện yêu cầu |
|---|---|
| **Tập trung** | Nhóm BI xây công thức 850 triệu, kiểm tra và làm cả dashboard điều hành lẫn các yêu cầu lọc chiến dịch. Marketing phải gửi yêu cầu mới nếu cần thêm góc nhìn. |
| **Tự phục vụ** | Marketing được tự kết nối và lập báo cáo. Nếu một nhân viên quên trừ hoàn tiền, báo cáo của họ hiện 870 triệu; nếu quên cả giảm giá, hiện 900 triệu. Sai khác xuất phát từ cách tính, không phải từ biểu đồ. |
| **Kết hợp** | Nhóm BI và tài chính quản lý chỉ số doanh thu thuần đã chứng nhận; marketing tự xây biểu đồ theo chiến dịch/cửa hàng từ bộ dữ liệu được cấp quyền, không tự thay công thức KPI chung. |

Ví dụ cho thấy **độ tin cậy của quyết định phụ thuộc trước tiên vào ý nghĩa và quản trị dữ liệu**. Dashboard được thiết kế đẹp không sửa được KPI sai.

## 6. Thiết kế mô hình kết hợp sao cho rõ trách nhiệm

Mô hình kết hợp thường là lựa chọn thực tế nhưng cần được thiết kế thành quy trình cụ thể.

### 6.1. Phân vai

| Hoạt động | Người/nhóm chịu trách nhiệm chính | Nhóm phối hợp |
|---|---|---|
| Độ đúng của dữ liệu nguồn và quy tắc nghiệp vụ | Chủ sở hữu dữ liệu của hệ thống nguồn | Kỹ sư dữ liệu, BI, nghiệp vụ |
| Pipeline, mô hình dữ liệu dùng chung, kiểm tra chất lượng và lịch cập nhật | Đội dữ liệu/BI trung tâm | Chủ sở hữu nguồn |
| Định nghĩa KPI cốt lõi, ví dụ doanh thu thuần | Chủ sở hữu KPI được doanh nghiệp chỉ định | Tài chính/nghiệp vụ, đội BI |
| Báo cáo quản trị chính thức | Đơn vị phát hành được chỉ định | Chủ sở hữu KPI, đội BI |
| Phân tích thử nghiệm của từng bộ phận | Nhà phân tích nghiệp vụ trong phạm vi được cấp | Đội BI hỗ trợ |
| Phân quyền và rà soát truy cập | Bộ phận quản trị quyền/hệ thống theo chính sách công ty | Chủ sở hữu dữ liệu, BI |

**Một đầu việc cần có đúng một đầu mối chịu trách nhiệm cuối cùng**, dù nhiều người cùng tham gia. Chức danh cụ thể có thể khác nhau giữa các tổ chức; bảng trên là mẫu phân công, không phải sơ đồ tổ chức bắt buộc.

### 6.2. Hai luồng báo cáo

**Luồng 1 — Báo cáo chính thức:** tiếp nhận nhu cầu → xác nhận KPI và mức chi tiết → dùng dữ liệu đã kiểm định → kiểm tra với nguồn/sổ đối soát → phê duyệt → phát hành có phiên bản, người sở hữu và lịch cập nhật. Áp dụng cho báo cáo ban điều hành, tài chính và chỉ số cam kết chung.

**Luồng 2 — Phân tích tự phục vụ:** chọn bộ dữ liệu đã được cấp quyền → tự lọc, chia nhóm, trực quan hóa trong không gian của phòng ban → ghi rõ giả định và thời điểm dữ liệu → chia sẻ trong phạm vi phù hợp. Khi một phân tích được nhiều nhóm dùng hoặc trở thành căn cứ chính thức, đưa nó qua kiểm định và chuyển sang luồng 1.

Để chuyển một dashboard từ thử nghiệm sang chính thức, tối thiểu cần kiểm tra:

1. Nguồn dữ liệu, mức hạt (mỗi dòng biểu diễn điều gì) và các khóa nối có tránh nhân đôi bản ghi không?
2. KPI có khớp định nghĩa đã thống nhất và có xử lý bộ lọc thời gian/hoàn tiền không?
3. Dữ liệu có đủ mới so với mục đích ra quyết định và có cảnh báo khi cập nhật lỗi không?
4. Quyền xem/sửa/xuất có phù hợp với thông tin trong báo cáo không?
5. Ai chịu trách nhiệm, ai phê duyệt và người dùng báo lỗi qua đâu?

### 6.3. Nền tảng quản trị tối thiểu

- **Danh mục và từ điển dữ liệu:** tên bộ dữ liệu, nguồn, mô tả trường, mức hạt, chủ sở hữu, mức bảo mật và tần suất làm mới.
- **Danh mục KPI:** công thức, đơn vị, múi giờ/kỳ thời gian, bộ lọc mặc định, trường hợp ngoại lệ, người duyệt và phiên bản.
- **Dữ liệu được chứng nhận:** tạo bộ dữ liệu dùng chung đã kiểm tra, có nhãn rõ để người dùng chọn đúng nguồn.
- **Kiểm soát truy cập:** phân quyền tối thiểu cần thiết, tách môi trường thử nghiệm và phát hành, định kỳ rà soát chia sẻ.
- **Giám sát và hỗ trợ:** theo dõi lịch tải dữ liệu, cảnh báo sai lệch, nhật ký thay đổi và kênh tiếp nhận lỗi.
- **Hướng dẫn người dùng:** phân biệt số liệu chính thức với phân tích tạm, hiểu bộ lọc, phép nối và các giới hạn của dữ liệu.

## 7. Công cụ hỗ trợ, nhưng không thay thế mô hình vận hành

| Công cụ | Có thể dùng trong cách tổ chức nào? | Điểm cần kiểm soát |
|---|---|---|
| **Excel** | Báo cáo chuẩn do nhóm trung tâm phát hành hoặc phân tích linh hoạt bằng bảng, PivotTable và Power Query | File gửi qua lại dễ có nhiều phiên bản; cần rõ nguồn, công thức và quyền chia sẻ. |
| **Power BI** | Nhóm BI xuất bản semantic model dùng chung; phòng ban xây báo cáo trong workspace được cấp quyền | Quyền đối với semantic model/báo cáo, RLS khi cần, định nghĩa measure và quy trình chứng nhận. |
| **Tableau** | Nhóm dữ liệu phát hành nguồn dữ liệu dùng chung; nhóm nghiệp vụ tạo workbook và dashboard | Kiểm soát nguồn dữ liệu đã xuất bản, quyền dự án/nội dung và nguồn nào được tin cậy. |
| **Looker** | Mô hình ngữ nghĩa được định nghĩa và quản lý tập trung; người dùng khám phá trên những trường được cung cấp | Quản lý logic trong LookML, quyền truy cập và kiểm thử khi thay đổi định nghĩa. |

Ví dụ, một công ty dùng Power BI vẫn có thể rất tập trung nếu mọi yêu cầu báo cáo đều phải qua BI; cũng có thể vận hành kết hợp nếu các phòng ban được tự tạo báo cáo trên semantic model đã kiểm định. **Lựa chọn công cụ và lựa chọn mô hình quản trị là hai quyết định có liên quan nhưng khác nhau.**

## 8. Lộ trình áp dụng thực tế

**Bước 1 — Khảo sát nhu cầu.** Liệt kê các báo cáo đang dùng, người ra quyết định, tần suất, độ nhạy dữ liệu, số lần yêu cầu thay đổi và thời gian chờ. Phân loại báo cáo chính thức, báo cáo tác nghiệp và phân tích thử nghiệm.

**Bước 2 — Chốt ranh giới quản trị.** Chọn các KPI phải có một định nghĩa chung. Xác định dữ liệu nào được tự khám phá, dữ liệu nào chỉ được xem qua báo cáo chuẩn và ai có quyền phê duyệt.

**Bước 3 — Củng cố dữ liệu dùng chung.** Kiểm tra khóa nối, hạt dữ liệu, quy tắc đối soát, lịch cập nhật, chất lượng và quyền truy cập trước khi mở rộng số người dùng.

**Bước 4 — Thí điểm có phạm vi.** Chọn một nhóm nghiệp vụ, một bộ dữ liệu và một số câu hỏi phân tích thường gặp. Ghi nhận thời gian tạo báo cáo, lỗi phát hiện và mức độ tự chủ để điều chỉnh.

**Bước 5 — Thiết lập vòng đời báo cáo.** Tách bản thử nghiệm khỏi bản chính thức; có quy trình yêu cầu chứng nhận, kiểm tra, phát hành, đổi phiên bản và thu hồi nội dung cũ.

**Bước 6 — Đào tạo và theo dõi.** Hướng dẫn đọc định nghĩa KPI, dùng bộ lọc, xác định độ mới của dữ liệu, quản lý chia sẻ và báo lỗi. Đánh giá định kỳ rồi mới mở rộng phạm vi tự phục vụ.

### Chỉ số theo dõi sau triển khai

Không nên chỉ đếm số dashboard được tạo. Nên theo dõi đồng thời:

- **Thời gian đáp ứng:** thời gian từ yêu cầu tới khi có phân tích hữu ích, tách yêu cầu chuẩn và yêu cầu tự phục vụ.
- **Mức sử dụng:** số báo cáo được dùng thực sự, nhóm người dùng quay lại, báo cáo bị bỏ quên.
- **Tính nhất quán:** số lần phát hiện cùng KPI nhưng khác kết quả hoặc khác định nghĩa.
- **Chất lượng dữ liệu:** tỷ lệ tải dữ liệu đúng lịch, số lỗi đối soát và thời gian xử lý sự cố.
- **Mức độ tự chủ có kiểm soát:** tỷ lệ phân tích nghiệp vụ hoàn thành trên dữ liệu đã cấp quyền mà không cần nhóm BI xây toàn bộ.
- **Rủi ro:** sự cố quyền truy cập và số báo cáo chính thức thiếu chủ sở hữu hoặc thiếu quy trình kiểm định.

Đặt mốc ban đầu trước thí điểm, rồi so sánh kết quả theo cùng cách đo. Tăng số báo cáo tự phục vụ nhưng tăng lỗi số liệu không phải là một thành công trọn vẹn.

## 9. Bài tập tình huống vận dụng

Một công ty bán lẻ có 12 cửa hàng, khoảng 3.000 đơn mỗi ngày. Kho dữ liệu được cập nhật vào ban đêm. Công ty có 2 chuyên viên BI trung tâm và 8 nhà phân tích ở các phòng ban. Ban giám đốc muốn bảng doanh thu và lợi nhuận được đối soát hằng tháng; marketing cần tự thử cách phân nhóm chiến dịch hằng ngày. Dữ liệu khách hàng có thông tin liên hệ cần hạn chế truy cập.

**Yêu cầu:**

1. Đề xuất mô hình BI cho công ty và nêu ít nhất ba tiêu chí dẫn đến lựa chọn.
2. Chỉ rõ ai nên quản lý KPI doanh thu chính thức, ai được thiết kế dashboard chiến dịch, ai quản lý quyền xem dữ liệu khách hàng.
3. Đề xuất ít nhất hai quy tắc kiểm soát và hai chỉ số để đánh giá sau thí điểm.
4. Cho biết tình huống nào sẽ khiến bạn điều chỉnh đề xuất.

**Gợi ý tự đối chiếu:** Mô hình kết hợp là phương án hợp lý để xem xét: báo cáo tài chính và KPI cốt lõi được kiểm định tập trung, còn marketing tự phân tích từ dữ liệu đã cấp quyền. Quyền dữ liệu liên hệ cần quản lý riêng; không cấp rộng chỉ vì nhân viên có quyền tạo dashboard. Lịch cập nhật ban đêm phù hợp với phân tích theo ngày nếu dữ liệu đã sẵn sàng trước giờ sử dụng; nếu cần quyết định theo giờ thì phải đánh giá lại độ mới. Chất lượng và thời gian đáp ứng nên được đo đồng thời. Một phương án tập trung có thể hợp lý hơn trong giai đoạn đầu nếu dữ liệu chưa đáng tin hoặc 8 nhà phân tích chưa đủ kỹ năng.

## 10. Ghi nhớ khi lựa chọn

- **Tập trung** ưu tiên sự thống nhất và đầu mối kiểm soát, phù hợp với báo cáo quan trọng nhưng có thể chậm khi nhu cầu tăng.
- **Tự phục vụ** tăng tốc khám phá và quyền chủ động, chỉ bền vững khi dữ liệu, kỹ năng và quyền truy cập được quản trị.
- **Kết hợp** đặt tiêu chuẩn chung ở nơi cần thống nhất và trao quyền ở nơi cần linh hoạt; cần xác định trách nhiệm, quy trình chứng nhận và luồng phát hành.
- Quyết định tốt dựa trên **rủi ro, nhu cầu, con người, nền tảng dữ liệu và khả năng vận hành**, sau đó được kiểm chứng bằng số liệu sử dụng và chất lượng thực tế.

Mục tiêu cuối cùng không phải sở hữu thật nhiều dashboard, mà là giúp đúng người ra quyết định kịp thời dựa trên **chỉ số đúng nghĩa, dữ liệu đủ tin cậy và phạm vi truy cập phù hợp**.
