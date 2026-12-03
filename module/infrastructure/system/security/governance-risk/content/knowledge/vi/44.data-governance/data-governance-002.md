# Data owner và steward

Data Owner và Data Steward là hai vai trò nền tảng trong quản trị dữ liệu (data governance). Data Owner chịu trách nhiệm giải trình đối với dữ liệu thuộc phạm vi mình quản lý, bao gồm mục đích sử dụng, mức độ quan trọng, quy tắc truy cập, chất lượng cần đạt và quyết định xử lý các vấn đề vượt thẩm quyền vận hành. Data Steward hỗ trợ thực thi các quy tắc đó trong hoạt động hằng ngày: duy trì định nghĩa, metadata, tiêu chuẩn chất lượng, quy trình xử lý sai lệch và phối hợp giữa các đơn vị sử dụng dữ liệu.

Hai vai trò cần phối hợp chặt chẽ. Nếu chỉ có Data Owner mà không có người làm công việc stewardship, chính sách có thể không đi vào vận hành. Nếu chỉ có Data Steward mà không có Data Owner chịu trách nhiệm quyết định, các vấn đề về quyền truy cập, mục đích sử dụng, chất lượng hoặc rủi ro có thể bị treo vì không ai có thẩm quyền chốt hướng xử lý.

Trong quản trị rủi ro an toàn thông tin, việc xác định rõ chủ sở hữu và người quản trị dữ liệu giúp tổ chức biết ai chịu trách nhiệm bảo vệ dữ liệu, ai phê duyệt truy cập, ai xác định mức nhạy cảm, ai xử lý dữ liệu sai lệch và ai chấp nhận rủi ro còn lại. Vai trò cần gắn với data domain, tài sản, quy trình, hệ thống và bằng chứng cụ thể; trách nhiệm phải được thực thi trong hoạt động hằng ngày.

## Data Owner là ai?

Data Owner là cá nhân hoặc vai trò quản lý có trách nhiệm giải trình đối với một data domain, tập dữ liệu hoặc nhóm dữ liệu được giao. Owner thường là người hiểu mục đích nghiệp vụ và có thẩm quyền đưa ra quyết định về cách dữ liệu được sử dụng, bảo vệ, chia sẻ và duy trì.

Data Owner không nhất thiết trực tiếp quản trị cơ sở dữ liệu hoặc xử lý từng bản ghi. Trách nhiệm chính là bảo đảm dữ liệu được quản lý phù hợp với mục tiêu, nghĩa vụ, khẩu vị rủi ro và quy tắc của tổ chức. Owner cần bảo đảm có người thực hiện công việc stewardship, có kiểm soát phù hợp và có cơ chế giám sát.

Ví dụ, Giám đốc Nhân sự có thể là Data Owner của domain dữ liệu nhân sự vì đơn vị này xác định mục đích nghiệp vụ, nhu cầu sử dụng và yêu cầu chất lượng của hồ sơ nhân viên. Đội nền tảng có thể lưu trữ và vận hành hệ thống HR, nhưng không tự quyết định mục đích nghiệp vụ hoặc quyền sử dụng dữ liệu nhân sự.

## Data Steward là ai?

Data Steward là người hoặc vai trò được giao quản trị dữ liệu ở cấp vận hành. Steward làm việc gần với dữ liệu và quy trình nghiệp vụ để chuyển chính sách và quyết định của Owner thành quy tắc có thể áp dụng, theo dõi và kiểm tra.

Steward có thể phụ trách:

- duy trì định nghĩa dữ liệu, thuật ngữ nghiệp vụ và metadata;
- xác định quy tắc chất lượng, ngưỡng và cách đo;
- theo dõi lỗi, dữ liệu thiếu, trùng hoặc không nhất quán;
- điều phối việc sửa dữ liệu và phân tích nguyên nhân;
- duy trì phân loại, nhãn nhạy cảm và thông tin nguồn gốc;
- rà soát yêu cầu truy cập theo quy tắc đã được phê duyệt;
- phối hợp với kỹ thuật, an toàn thông tin, quyền riêng tư và đơn vị sử dụng;
- cập nhật catalog, data dictionary và hồ sơ xử lý;
- báo cáo vấn đề, ngoại lệ và xu hướng cho Data Owner.

Steward thường không có quyền tự mình thay đổi mục đích xử lý, mở rộng quyền truy cập nhạy cảm hoặc chấp nhận rủi ro vượt thẩm quyền. Khi gặp tình huống cần quyết định, Steward phải cung cấp dữ kiện và đề xuất để Owner hoặc người được ủy quyền xem xét.

## Phân biệt Data Owner, Data Steward và các vai trò liên quan

Các vai trò trong quản trị dữ liệu có thể giao thoa nhưng không nên nhập nhằng trách nhiệm:

| Vai trò | Trọng tâm | Quyết định hoặc công việc chính |
|---|---|---|
| Data Owner | Trách nhiệm giải trình và quyết định nghiệp vụ | Mục đích, mức quan trọng, quy tắc sử dụng, yêu cầu chất lượng, quyền truy cập và chấp nhận rủi ro trong thẩm quyền |
| Data Steward | Quản trị dữ liệu hằng ngày | Định nghĩa, metadata, quy tắc chất lượng, theo dõi lỗi và điều phối xử lý |
| Data Custodian | Vận hành kỹ thuật và bảo quản dữ liệu | Lưu trữ, sao lưu, phân quyền kỹ thuật, cấu hình, phục hồi và kiểm soát nền tảng |
| Data Architect | Thiết kế cấu trúc và luồng dữ liệu | Mô hình dữ liệu, tích hợp, chuẩn kiến trúc và thiết kế nền tảng |
| Data Consumer/User | Sử dụng dữ liệu theo mục đích được phép | Truy cập và sử dụng đúng chính sách, báo lỗi và bảo vệ dữ liệu |
| Privacy Officer/DPO nếu có | Tư vấn và giám sát chuyên môn về quyền riêng tư | Hướng dẫn nghĩa vụ, đánh giá tác động và tư vấn xử lý dữ liệu theo vai trò được giao |
| Information Security | Quản lý rủi ro và kiểm soát an toàn thông tin | Phân loại bảo mật, tiêu chuẩn bảo vệ, giám sát và ứng phó sự cố |

Data Owner chịu trách nhiệm về quyết định nghiệp vụ đối với dữ liệu; Data Custodian chịu trách nhiệm triển khai biện pháp kỹ thuật theo yêu cầu được phê duyệt. Data Steward kết nối hai phía bằng quy tắc, metadata và quy trình vận hành. Một người có thể kiêm nhiều vai trò ở tổ chức nhỏ, nhưng cần ghi rõ trách nhiệm và tránh tự phê duyệt các quyết định có xung đột lợi ích.

Data Owner cũng không mặc nhiên đồng nghĩa với chủ thể dữ liệu (data subject), người tạo dữ liệu, người quản trị hệ thống hoặc Data Controller theo một khuôn khổ pháp lý cụ thể. Đây là các khái niệm khác nhau. Vai trò pháp lý của tổ chức trong hoạt động xử lý cần được xác định theo luật áp dụng và thực tế quyết định mục đích/phương tiện xử lý.

## Data domain và phạm vi sở hữu

Data domain là nhóm dữ liệu được tổ chức theo một lĩnh vực nghiệp vụ hoặc chủ đề có ý nghĩa chung, chẳng hạn khách hàng, nhân sự, sản phẩm, nhà cung cấp, tài chính hoặc vận hành. Xác định domain giúp phân chia trách nhiệm theo ngữ cảnh nghiệp vụ và tránh tình trạng một tập dữ liệu có nhiều người cùng nghĩ rằng bên khác đang sở hữu.

Một domain nên có:

- tên và mô tả rõ ràng;
- ranh giới và loại dữ liệu bao gồm;
- Data Owner và người thay thế khi vắng mặt;
- Data Steward hoặc nhóm stewardship;
- hệ thống nguồn và hệ thống sử dụng;
- các thuật ngữ, định nghĩa và phần tử dữ liệu quan trọng;
- mức phân loại và yêu cầu bảo vệ;
- quy tắc chất lượng và chỉ số theo dõi;
- quy trình truy cập, chia sẻ, sửa đổi và lưu giữ;
- liên kết đến rủi ro, kiểm soát và nghĩa vụ liên quan.

Không nên chia domain chỉ theo sơ đồ phòng ban nếu dữ liệu được dùng xuyên suốt nhiều đơn vị. Ví dụ, dữ liệu khách hàng có thể được tạo bởi bán hàng, cập nhật bởi chăm sóc khách hàng, xử lý bởi hệ thống thanh toán và phân tích bởi bộ phận sản phẩm. Cần xác định một Owner chịu trách nhiệm cuối cùng cho domain hoặc xác định ranh giới dữ liệu và quyền quyết định giữa các Owner.

### Xác định phạm vi sở hữu

Khi giao domain, tổ chức cần trả lời:

1. Dữ liệu phục vụ mục đích nghiệp vụ nào?
2. Đơn vị nào có thẩm quyền quyết định mục đích và quy tắc sử dụng?
3. Hệ thống nào tạo, lưu, biến đổi hoặc chia sẻ dữ liệu?
4. Dữ liệu nào được coi là nguồn chính thức (system of record)?
5. Có bản sao, dẫn xuất hoặc dữ liệu tổng hợp nào cần quản lý?
6. Đơn vị nào chịu trách nhiệm chất lượng tại từng điểm trong luồng?
7. Ai phê duyệt quyền truy cập và chia sẻ ra bên ngoài?
8. Ai chịu trách nhiệm xử lý sự cố và yêu cầu liên quan?

Một domain có thể có nhiều steward theo đơn vị hoặc hệ thống, nhưng cần cơ chế thống nhất để giải quyết định nghĩa và quy tắc chung. Nếu không, cùng một trường dữ liệu có thể mang ý nghĩa khác nhau trong báo cáo và hệ thống.

## Trách nhiệm của Data Owner

### 1. Xác định mục đích và giá trị nghiệp vụ

Owner xác định dữ liệu được dùng để làm gì, kết quả nào cần đạt và trường hợp sử dụng nào được phép. Mục đích cần được mô tả đủ cụ thể để đánh giá tính cần thiết, phạm vi truy cập và rủi ro. Khi mục đích thay đổi, Owner cần xem xét ảnh hưởng đến quyền riêng tư, nghĩa vụ, chất lượng, lưu giữ và các bên nhận dữ liệu.

### 2. Phê duyệt quy tắc và tiêu chuẩn dữ liệu

Owner phê duyệt định nghĩa quan trọng, quy tắc nghiệp vụ, tiêu chí chất lượng, mức phân loại và tiêu chuẩn sử dụng. Steward có thể soạn thảo và đề xuất, nhưng Owner chịu trách nhiệm bảo đảm quy tắc phù hợp với nghiệp vụ và được áp dụng.

### 3. Quyết định quyền truy cập và chia sẻ

Owner xác định nhóm người dùng, mục đích và mức truy cập được phép; phê duyệt hoặc ủy quyền phê duyệt theo ma trận quyền; xem xét yêu cầu chia sẻ dữ liệu và ngoại lệ. Quyết định cần tuân theo chính sách phân quyền, nguyên tắc tối thiểu và yêu cầu tách biệt nhiệm vụ.

### 4. Chịu trách nhiệm về chất lượng

Owner xác định mức chất lượng cần đạt đối với dữ liệu trọng yếu, ưu tiên xử lý vấn đề và bảo đảm có nguồn lực để khắc phục. Owner cần hiểu tác động của dữ liệu sai đối với quyết định, giao dịch, báo cáo, khách hàng và nghĩa vụ tuân thủ.

### 5. Bảo đảm quản lý rủi ro và kiểm soát

Owner phối hợp với an toàn thông tin, quyền riêng tư và quản lý rủi ro để xác định rủi ro đối với dữ liệu; bảo đảm có kiểm soát phù hợp; theo dõi rủi ro còn lại; và chuyển cấp khi vấn đề vượt khẩu vị hoặc thẩm quyền.

### 6. Phê duyệt lưu giữ, lưu trữ và hủy dữ liệu

Owner xác nhận nhu cầu nghiệp vụ và phối hợp với pháp chế/tuân thủ để xác định thời hạn lưu giữ. Khi dữ liệu hết mục đích hoặc hết thời hạn, Owner bảo đảm có quyết định xóa, ẩn danh, lưu trữ hạn chế hoặc giữ lại theo nghĩa vụ hợp lệ. Quyết định cần có căn cứ và bằng chứng.

### 7. Bảo đảm nguồn lực và giám sát

Owner chỉ định steward, xác định năng lực và thời gian cần thiết, xem báo cáo chất lượng/rủi ro và theo dõi hành động quá hạn. Trách nhiệm không hoàn thành chỉ bằng việc bổ nhiệm một steward nếu Owner không giám sát và giải quyết vấn đề cần quyết định.

## Trách nhiệm của Data Steward

### 1. Duy trì định nghĩa và metadata

Steward duy trì business glossary, data dictionary, mô tả phần tử dữ liệu, định dạng, đơn vị đo, quy tắc hợp lệ, nguồn gốc và quan hệ giữa các tập dữ liệu. Định nghĩa cần rõ ràng, nhất quán và được phiên bản hóa khi thay đổi.

Ví dụ, “ngày khách hàng hoạt động gần nhất” có thể được hiểu là ngày đăng nhập, ngày phát sinh giao dịch hoặc ngày tương tác hỗ trợ. Steward cần làm rõ định nghĩa nghiệp vụ, quy tắc tính và nguồn dữ liệu để các báo cáo không đưa ra kết quả khác nhau.

### 2. Theo dõi chất lượng dữ liệu

Steward phối hợp xác định quy tắc kiểm tra, chạy hoặc theo dõi các phép đo, phân tích xu hướng và quản lý issue. Steward cần phân biệt lỗi dữ liệu tại nguồn, lỗi tích hợp, lỗi biến đổi và lỗi sử dụng; sau đó chuyển đến nhóm chịu trách nhiệm khắc phục.

### 3. Điều phối quyền truy cập theo chính sách

Steward hỗ trợ xác minh mục đích, phạm vi và thông tin của yêu cầu truy cập; kiểm tra yêu cầu có phù hợp quy tắc domain; ghi nhận quyết định; và rà soát quyền theo chu kỳ nếu được giao. Việc phê duyệt cuối cùng cần thuộc về Owner hoặc người được ủy quyền.

### 4. Quản lý vấn đề và ngoại lệ

Steward ghi nhận vấn đề, mức độ ảnh hưởng, hệ thống liên quan, người xử lý và thời hạn. Steward theo dõi tiến độ, kiểm tra kết quả, lưu bằng chứng và chuyển cấp nếu vấn đề quá hạn hoặc ảnh hưởng vượt ngưỡng.

### 5. Phối hợp giữa các đơn vị

Steward là đầu mối nghiệp vụ khi dữ liệu đi qua nhiều hệ thống hoặc đơn vị. Steward giúp thống nhất thuật ngữ, xác định nguồn chính thức, điều phối xử lý sai lệch và thông báo thay đổi định nghĩa đến người sử dụng.

### 6. Duy trì hồ sơ và bằng chứng

Steward cập nhật catalog, glossary, data lineage, quy tắc chất lượng, lịch sử thay đổi, issue log và các bằng chứng được yêu cầu. Hồ sơ cần cho phép truy xuất ai đã thay đổi dữ liệu hoặc định nghĩa, khi nào và dựa trên quyết định nào.

## Trách nhiệm theo vòng đời dữ liệu

Data Owner và Data Steward cần phối hợp trong toàn bộ vòng đời:

1. **Đề xuất và thu thập:** Owner phê duyệt mục đích và nhu cầu; Steward mô tả dữ liệu, nguồn và quy tắc đầu vào.
2. **Tạo lập và nhập dữ liệu:** Owner xác định tiêu chí chất lượng; Steward theo dõi dữ liệu thiếu, sai định dạng hoặc trùng.
3. **Lưu trữ và phân loại:** Owner xác nhận mức nhạy cảm và nhu cầu nghiệp vụ; Steward duy trì metadata và nhãn phân loại; Custodian triển khai kiểm soát kỹ thuật.
4. **Sử dụng và chia sẻ:** Owner quyết định mục đích và quyền; Steward điều phối yêu cầu, metadata và theo dõi sử dụng; người dùng tuân thủ điều kiện.
5. **Biến đổi và tích hợp:** Owner xác nhận định nghĩa và ý nghĩa nghiệp vụ; Steward theo dõi lineage, mapping và chất lượng sau biến đổi.
6. **Lưu giữ:** Owner phê duyệt thời hạn theo nhu cầu và nghĩa vụ; Steward theo dõi dữ liệu đến hạn; Custodian thực thi chính sách trên nền tảng.
7. **Xóa hoặc ẩn danh:** Owner xác nhận căn cứ và phạm vi; Steward theo dõi danh sách; Custodian thực hiện và cung cấp bằng chứng kỹ thuật.
8. **Sự cố và cải tiến:** Owner quyết định ưu tiên và rủi ro; Steward hỗ trợ xác định dữ liệu bị ảnh hưởng, nguồn và người dùng; các nhóm chuyên môn điều tra và khắc phục.

~~~mermaid
flowchart TD
    A[Data Owner xác định mục đích và quy tắc] --> B[Data Steward chuyển thành metadata và tiêu chí vận hành]
    B --> C[Data Custodian triển khai trên hệ thống]
    C --> D[Người dùng khai thác theo quyền]
    D --> E[Steward theo dõi chất lượng và vấn đề]
    E --> F{Vượt ngưỡng hoặc cần quyết định?}
    F -->|Không| E
    F -->|Có| G[Chuyển Data Owner và chuyên gia liên quan]
    G --> H[Quyết định, khắc phục hoặc chấp nhận rủi ro]
    H --> B
~~~

Sơ đồ thể hiện vòng phản hồi giữa quyết định, vận hành và giám sát. Owner không cần xử lý mọi lỗi nhỏ, nhưng cần đặt ngưỡng rõ để Steward có thể giải quyết trong phạm vi được giao và chuyển cấp đúng lúc.

## Quản trị chất lượng dữ liệu

Chất lượng dữ liệu (data quality) là mức độ dữ liệu phù hợp với mục đích sử dụng. Một tập dữ liệu có thể đủ tốt cho phân tích xu hướng nhưng không đủ tốt cho thanh toán hoặc báo cáo bắt buộc. Owner cần xác định mức chất lượng theo trường hợp sử dụng và mức tác động.

Các chiều chất lượng thường gặp:

- **Accuracy – độ chính xác:** dữ liệu phản ánh đúng đối tượng hoặc sự kiện thực tế.
- **Completeness – tính đầy đủ:** các trường hoặc bản ghi cần thiết không bị thiếu.
- **Consistency – tính nhất quán:** cùng một dữ liệu không mâu thuẫn giữa hệ thống hoặc báo cáo.
- **Timeliness – tính kịp thời:** dữ liệu được cập nhật trong thời gian phù hợp với nhu cầu.
- **Validity – tính hợp lệ:** dữ liệu tuân theo định dạng, miền giá trị và quy tắc nghiệp vụ.
- **Uniqueness – tính duy nhất:** không có bản ghi trùng ngoài trường hợp được phép.

Data Owner cần phê duyệt ngưỡng và mức chấp nhận; Data Steward xây quy tắc đo, theo dõi và điều phối sửa lỗi. Ví dụ, đối với dữ liệu tài khoản ngân hàng phục vụ thanh toán, độ chính xác và tính hợp lệ có thể là tiêu chí trọng yếu; với dữ liệu phân tích hành vi tổng hợp, tính kịp thời có thể quan trọng hơn một số trường tùy chọn.

### Quy trình xử lý data quality issue

1. Phát hiện qua kiểm tra tự động, phản hồi người dùng hoặc đối chiếu nguồn.
2. Ghi nhận issue với mã, mô tả, dữ liệu, hệ thống, thời gian và phạm vi.
3. Phân loại mức độ theo tác động nghiệp vụ, an toàn thông tin và tuân thủ.
4. Xác định nguồn gốc và nguyên nhân gốc.
5. Giao nhóm chịu trách nhiệm sửa tại nguồn hoặc trong pipeline.
6. Xác minh kết quả và kiểm tra dữ liệu dẫn xuất bị ảnh hưởng.
7. Cập nhật metadata, quy tắc hoặc quy trình để ngăn tái diễn.
8. Đóng issue khi có bằng chứng và thông báo cho các bên sử dụng dữ liệu.

Không nên chỉ sửa bản ghi ở báo cáo cuối nếu nguyên nhân nằm ở hệ thống nguồn. Cần khắc phục tại điểm tạo hoặc biến đổi dữ liệu phù hợp để lỗi không tiếp tục lan truyền.

## Metadata, glossary và data lineage

Metadata là thông tin mô tả dữ liệu, chẳng hạn tên, định nghĩa, kiểu, nguồn, chủ sở hữu, phân loại, thời hạn lưu giữ và quy tắc truy cập. Business glossary giúp thống nhất thuật ngữ nghiệp vụ; data dictionary mô tả trường và cấu trúc; data lineage cho biết dữ liệu đi từ nguồn nào qua các bước biến đổi đến nơi sử dụng.

Data Steward thường duy trì hoặc điều phối các nội dung này, còn Owner phê duyệt định nghĩa và quy tắc có ý nghĩa nghiệp vụ. Metadata hữu ích cần:

- có định nghĩa rõ, tránh từ ngữ mơ hồ;
- liên kết với domain và người chịu trách nhiệm;
- ghi nguồn và thời điểm cập nhật;
- thể hiện mức phân loại và hạn chế sử dụng;
- mô tả quan hệ, phép biến đổi và nguồn gốc;
- có lịch sử thay đổi và trạng thái phê duyệt.

Khi định nghĩa dữ liệu thay đổi, cần đánh giá tác động đến báo cáo, tích hợp, hợp đồng, kiểm soát và người dùng. Một thay đổi tên trường có thể ít ảnh hưởng; thay đổi ý nghĩa nghiệp vụ hoặc cách tính chỉ số có thể làm sai lệch quyết định và báo cáo đã phát hành.

## Quản lý truy cập và chia sẻ dữ liệu

Data Owner chịu trách nhiệm xác định ai được dùng dữ liệu, vì mục đích gì và ở mức nào. Quyết định nên dựa trên phân loại, nhu cầu công việc, nghĩa vụ, rủi ro và nguyên tắc quyền tối thiểu.

Steward hỗ trợ quy trình bằng cách:

- kiểm tra domain và tập dữ liệu được yêu cầu;
- xác minh mục đích, người dùng, hệ thống và thời hạn;
- đối chiếu yêu cầu với ma trận quyền đã phê duyệt;
- nêu điều kiện sử dụng và hạn chế chia sẻ;
- theo dõi quyền hết hạn hoặc không còn nhu cầu;
- phối hợp rà soát định kỳ và xử lý ngoại lệ.

Custodian hoặc quản trị hệ thống thực thi quyền trên nền tảng. Việc Owner phê duyệt không thay thế việc cấu hình đúng, kiểm thử và ghi log. Tương tự, Custodian không nên tự quyết định mục đích nghiệp vụ chỉ vì có khả năng kỹ thuật cấp quyền.

Đối với dữ liệu nhạy cảm, cần xem xét tách nhiệm vụ, phê duyệt kép, masking, tokenization, mã hóa, kiểm soát xuất dữ liệu và giám sát truy cập. Chia sẻ ra bên ngoài cần được rà soát về căn cứ, hợp đồng, phạm vi và biện pháp bảo vệ trước khi thực hiện.

## Phân loại dữ liệu, quyền riêng tư và an toàn thông tin

Owner cần bảo đảm dữ liệu trong domain được phân loại theo chính sách của tổ chức. Steward duy trì nhãn, metadata và thông tin phạm vi để người dùng cùng hệ thống áp dụng đúng kiểm soát.

Phân loại có thể dựa trên:

- mức độ ảnh hưởng nếu dữ liệu bị tiết lộ;
- mức độ ảnh hưởng nếu dữ liệu bị sửa hoặc mất;
- yêu cầu về tính sẵn sàng;
- dữ liệu cá nhân hoặc dữ liệu nhạy cảm;
- bí mật kinh doanh, tài chính hoặc thông tin hợp đồng;
- nghĩa vụ pháp lý và yêu cầu của khách hàng;
- phạm vi chia sẻ và nhóm người có quyền truy cập.

Data Owner và Steward cần phối hợp với quyền riêng tư và an toàn thông tin để xác định mục đích, cơ sở xử lý, thời hạn lưu giữ, quyền cá nhân, luồng chia sẻ và biện pháp bảo vệ. Việc gắn nhãn dữ liệu không tự động chứng minh tuân thủ; cần có kiểm soát và bằng chứng vận hành.

## Xử lý sự cố và yêu cầu liên quan đến dữ liệu

Khi xảy ra sự cố, Owner cần hỗ trợ xác định giá trị nghiệp vụ, phạm vi và hậu quả; Steward giúp truy xuất định nghĩa, nguồn, lineage, bản ghi và các bên sử dụng; Custodian cung cấp log, cấu hình và bằng chứng kỹ thuật; an toàn thông tin điều phối ứng phó theo quy trình.

Data Owner cần được thông báo khi:

- dữ liệu trong domain bị truy cập, tiết lộ, sửa đổi hoặc mất trái phép;
- dữ liệu sai lệch ảnh hưởng giao dịch, báo cáo hoặc quyết định;
- nguồn dữ liệu hoặc pipeline bị gián đoạn;
- quyền truy cập vượt phạm vi hoặc chia sẻ sai đối tượng;
- nhà cung cấp thông báo sự cố ảnh hưởng dữ liệu;
- có yêu cầu của cá nhân hoặc cơ quan cần quyết định nghiệp vụ.

Steward hỗ trợ đánh giá dữ liệu nào bị ảnh hưởng, mức độ quan trọng, nguồn gốc và người nhận. Các quyết định thông báo, nghĩa vụ pháp lý và truyền thông cần được thực hiện cùng pháp chế/quyền riêng tư theo vai trò và quy trình đã thiết lập.

## RACI giữa Data Owner và Data Steward

RACI giúp làm rõ ai thực hiện (Responsible), ai chịu trách nhiệm cuối cùng (Accountable), ai được tham vấn (Consulted) và ai cần được thông báo (Informed). Bảng sau là ví dụ; tổ chức cần điều chỉnh theo cơ cấu và thẩm quyền thực tế.

| Hoạt động | Data Owner | Data Steward | Data Custodian | Security/Privacy/Legal |
|---|---|---|---|---|
| Xác định mục đích sử dụng domain | A | R/C | I | C |
| Phê duyệt định nghĩa nghiệp vụ trọng yếu | A | R | C | C |
| Duy trì glossary và metadata | A | R | C | C |
| Đặt ngưỡng chất lượng | A | R/C | C | C |
| Theo dõi và điều phối data quality issue | A | R | R/C | C |
| Phê duyệt truy cập dữ liệu | A | R/C | C | C |
| Cấu hình quyền trên hệ thống | I/A theo mô hình | C | R | C |
| Phân loại và yêu cầu bảo vệ | A | R/C | C | C |
| Đánh giá rủi ro và biện pháp | A cho rủi ro domain | R/C | C | R/C |
| Quyết định lưu giữ/xóa theo nhu cầu nghiệp vụ | A | R/C | R về thực thi | C |
| Chấp nhận rủi ro còn lại | A theo thẩm quyền | C | C | C |
| Báo cáo chỉ số domain | A | R | C | I/C |

Một hoạt động nên có một vai trò Accountable rõ ràng. Nếu có nhiều Data Owner cùng liên quan, cần xác định quyền quyết định cho từng phần dữ liệu hoặc thiết lập cơ chế đồng phê duyệt. Không nên để mọi bên cùng được ghi là A khiến trách nhiệm cuối cùng không rõ.

## Cơ chế phối hợp và xử lý bất đồng

Tranh luận thường xuất hiện khi các đơn vị có cách hiểu khác nhau về định nghĩa, chất lượng, mục đích hoặc quyền sử dụng dữ liệu. Một cơ chế xử lý có thể gồm:

1. Steward ghi nhận vấn đề, định nghĩa đang tranh luận và các hệ thống/báo cáo bị ảnh hưởng.
2. Các bên cung cấp ví dụ, nguồn dữ liệu và tác động của từng cách hiểu.
3. Steward đề xuất định nghĩa hoặc quy tắc chung dựa trên tiêu chuẩn đã có.
4. Data Owner quyết định trong phạm vi domain và thông báo các bên liên quan.
5. Nếu vấn đề liên quan nhiều domain, ảnh hưởng chiến lược hoặc vượt thẩm quyền, chuyển đến Data Governance Council hoặc cấp quản trị được giao.
6. Cập nhật glossary, catalog, quy trình, hệ thống và thông báo thay đổi.

Quyết định cần lưu lý do, người phê duyệt, ngày hiệu lực và các hệ thống chịu tác động. Nếu chưa thể thống nhất ngay, cần ghi rõ cách xử lý tạm thời và thời hạn giải quyết; không nên để hai định nghĩa xung đột tồn tại mà người dùng không được cảnh báo.

## Năng lực cần có

Data Owner cần hiểu mục tiêu nghiệp vụ, giá trị và rủi ro của dữ liệu, quyền quyết định, nghĩa vụ liên quan và khả năng phân bổ nguồn lực. Owner cần có thẩm quyền thực tế để phê duyệt quy tắc và xử lý xung đột.

Data Steward cần có:

- hiểu biết nghiệp vụ và thuật ngữ domain;
- kiến thức về cấu trúc dữ liệu, metadata và lineage;
- kỹ năng phân tích chất lượng và nguyên nhân lỗi;
- khả năng phối hợp giữa nghiệp vụ và kỹ thuật;
- hiểu biết cơ bản về phân loại, quyền truy cập, quyền riêng tư và bảo mật;
- kỹ năng quản lý issue, tài liệu và bằng chứng;
- khả năng báo cáo, giải thích và chuyển cấp vấn đề.

Đào tạo nên dựa trên dữ liệu thực tế của domain. Steward cần biết cách giải thích một quy tắc, kiểm tra một lỗi, xác định nguồn và theo dõi khắc phục; Owner cần biết cách ra quyết định khi chất lượng, chi phí, quyền riêng tư và nhu cầu sử dụng xung đột.

## Chỉ số theo dõi hiệu quả Owner và Steward

Chỉ số cần đo mức độ quản trị và kết quả, không chỉ đếm tài liệu hoặc số cuộc họp.

| Chỉ số | Mục đích | Vai trò theo dõi |
|---|---|---|
| Tỷ lệ domain có Owner và Steward được chỉ định | Độ bao phủ trách nhiệm | Data Governance Office |
| Tỷ lệ phần tử dữ liệu trọng yếu có định nghĩa và metadata | Mức độ hiểu và truy xuất dữ liệu | Steward |
| Tỷ lệ quy tắc chất lượng đạt ngưỡng | Chất lượng theo mục đích sử dụng | Steward, Owner chịu trách nhiệm |
| Số issue chất lượng quá hạn theo mức độ | Khả năng xử lý vấn đề | Steward theo dõi, Owner chuyển cấp |
| Thời gian trung bình xử lý issue | Hiệu quả điều phối và khắc phục | Steward |
| Tỷ lệ quyền truy cập được rà soát đúng kỳ | Hiệu lực governance truy cập | Owner/Steward phối hợp |
| Tỷ lệ dữ liệu trọng yếu có phân loại | Mức độ bao phủ kiểm soát bảo vệ | Steward, Security |
| Số ngoại lệ hoặc chia sẻ dữ liệu chưa được phê duyệt | Rủi ro sử dụng ngoài quy tắc | Owner |
| Tỷ lệ metadata được cập nhật sau thay đổi | Mức độ đồng bộ hồ sơ và thực tế | Steward |
| Tỷ lệ hành động khắc phục được xác minh | Hiệu lực xử lý nguyên nhân | Owner/Steward và assurance |

Mỗi chỉ số cần có định nghĩa, công thức, nguồn dữ liệu, tần suất, chủ sở hữu và ngưỡng. Ví dụ, tỷ lệ domain có Owner không nên chỉ dựa trên việc điền tên; cần xác minh người được giao hiểu và chấp nhận trách nhiệm, có quyền quyết định và có thời gian thực hiện.

## Ví dụ: quản trị domain dữ liệu khách hàng

Một doanh nghiệp có dữ liệu khách hàng được tạo từ website, ứng dụng bán hàng, hệ thống CRM và nền tảng hỗ trợ. Các đơn vị bán hàng, chăm sóc khách hàng, tài chính và phân tích đều sử dụng dữ liệu. Trước đây, cùng một trường “ngày hoạt động gần nhất” được tính khác nhau giữa các báo cáo; một số bản ghi thiếu mã định danh và yêu cầu chia sẻ dữ liệu chưa có người phê duyệt rõ.

Doanh nghiệp chỉ định Giám đốc Kinh doanh làm Data Owner của domain khách hàng vì đơn vị này chịu trách nhiệm về mục đích và quy tắc nghiệp vụ chính. Một chuyên viên quản trị dữ liệu làm Data Steward, phối hợp với CRM, chăm sóc khách hàng và đội dữ liệu. Đội nền tảng là Data Custodian chịu trách nhiệm lưu trữ, sao lưu và thực thi quyền kỹ thuật.

Owner phê duyệt định nghĩa “khách hàng hoạt động gần nhất” dựa trên sự kiện nghiệp vụ được thống nhất, xác định trường dữ liệu bắt buộc và ngưỡng chất lượng cho mã khách hàng. Steward cập nhật glossary và data dictionary, lập quy tắc phát hiện bản ghi thiếu mã, theo dõi tỷ lệ trùng và phối hợp sửa tại hệ thống nguồn. Yêu cầu truy cập mới phải nêu mục đích, nhóm dữ liệu, thời hạn và người sử dụng; Owner phê duyệt theo ma trận quyền.

Khi phát hiện một báo cáo chia sẻ dữ liệu liên hệ cho nhà cung cấp mà chưa có hồ sơ phê duyệt, Steward ghi nhận issue, xác định phạm vi và bên nhận, sau đó chuyển Owner cùng quyền riêng tư/pháp chế xem xét. Việc chia sẻ được tạm dừng theo quy trình cho đến khi có quyết định hợp lệ. Sau khi khắc phục, Steward cập nhật catalog, điều kiện chia sẻ và bằng chứng; Owner xem báo cáo chất lượng và ngoại lệ trong cuộc họp governance định kỳ.

Ví dụ cho thấy Owner chịu trách nhiệm quyết định và kết quả của domain, Steward duy trì quy tắc và điều phối công việc, còn Custodian triển khai trên hệ thống. Khi ba vai trò phối hợp, tổ chức có thể truy xuất từ định nghĩa dữ liệu đến quyền sử dụng, kiểm soát và bằng chứng.

## Những sai lầm thường gặp

- **Chỉ định Owner trên giấy:** người được giao không có thẩm quyền, nguồn lực hoặc không biết mình chịu trách nhiệm gì.
- **Đồng nhất Owner với quản trị viên hệ thống:** người vận hành nền tảng bị giao quyết định nghiệp vụ ngoài vai trò.
- **Giao Steward toàn bộ trách nhiệm:** Steward phải quyết định mục đích, quyền và rủi ro vượt thẩm quyền.
- **Không xác định ranh giới domain:** nhiều đơn vị cùng sở hữu hoặc không ai chịu trách nhiệm cho dữ liệu dùng chung.
- **Không có người thay thế:** vấn đề bị treo khi Owner hoặc Steward vắng mặt.
- **Đo chất lượng mà không có mục đích:** dùng một ngưỡng chung cho mọi trường hợp sử dụng.
- **Sửa dữ liệu ở báo cáo cuối:** không xử lý nguyên nhân tại nguồn hoặc pipeline.
- **Duy trì metadata nhưng không cập nhật:** định nghĩa và lineage không phản ánh hệ thống thực tế.
- **Phê duyệt truy cập không có thời hạn:** quyền tồn tại sau khi nhu cầu kết thúc.
- **Không lưu quyết định:** không thể giải thích ai đã phê duyệt, dựa trên căn cứ nào.
- **Không chuyển cấp vấn đề:** ngoại lệ nghiêm trọng và issue quá hạn không đến đúng người có thẩm quyền.
- **Coi có RACI là đủ:** trách nhiệm được ghi nhưng không có quy trình, bằng chứng và chỉ số giám sát.

## Tự kiểm tra mô hình Data Owner và Data Steward

Trước khi xác nhận một domain được quản trị đầy đủ, hãy kiểm tra domain có ranh giới và mục đích rõ; Data Owner có thẩm quyền và đã nhận trách nhiệm; Data Steward có thời gian và năng lực thực hiện; Data Custodian và các vai trò liên quan được phân định; định nghĩa, metadata, lineage và phân loại được duy trì; quy tắc chất lượng có ngưỡng và người xử lý; quyền truy cập và chia sẻ có quy trình phê duyệt; lưu giữ, xóa và sự cố có chủ sở hữu; issue có mức độ, thời hạn và cơ chế chuyển cấp; quyết định và ngoại lệ có bằng chứng; và chỉ số được báo cáo định kỳ. Nếu không thể xác định ai quyết định, ai thực hiện và ai xác minh một vấn đề dữ liệu, trách nhiệm governance của domain chưa rõ ràng.
