# Mô phỏng gia hạn, thay khóa và chuyển đổi điểm neo tin cậy

Vòng đời chứng chỉ không chỉ gồm cấp phát và chờ hết hạn. Tổ chức cần thường xuyên gia hạn chứng chỉ, thay cặp khóa, chuyển đổi CA hoặc thay điểm neo tin cậy (trust anchor). Những thay đổi này có thể diễn ra đồng thời trên nhiều dịch vụ, thiết bị và miền quản trị. Nếu một thành phần chuyển đổi quá sớm hoặc quá muộn, kết nối hợp lệ có thể bị gián đoạn; nếu giữ credential cũ quá lâu hoặc tin điểm neo mới chưa được xác minh, hệ thống có thể mở rộng phạm vi tin cậy ngoài dự kiến.

Bài học này là một bài thực hành thiết kế: người học mô phỏng một đợt gia hạn, một đợt thay khóa và một đợt chuyển đổi trust anchor cho một dịch vụ dùng chứng chỉ số. Mục tiêu là lập kế hoạch có kiểm soát, xác định trạng thái trước và sau mỗi bước, dự đoán lỗi, thiết kế kiểm thử và đưa ra tiêu chí nghiệm thu. Bài tập không phụ thuộc ngôn ngữ lập trình hoặc nền tảng triển khai; các vai trò, bảng kiểm và quyết định có thể áp dụng cho PKI, máy chủ, thiết bị, workload và hệ thống xác thực nói chung.

## 1. Mục tiêu thực hành

Sau bài tập, người học cần có khả năng:

1. Phân biệt gia hạn chứng chỉ giữ nguyên khóa với gia hạn đồng thời thay khóa.
2. Xác định khi nào cần rekey khẩn cấp thay vì chỉ gia hạn.
3. Lập inventory liên kết chủ thể, principal, chứng chỉ, issuer, SPKI và điểm triển khai.
4. Lập kế hoạch overlap có thời hạn để chuyển từ credential cũ sang credential mới.
5. Chuyển trust anchor theo trình tự bảo đảm các bên xác minh đã nhận điểm tin cậy mới trước khi dịch vụ dùng chain mới.
6. Phân biệt chuyển đổi có kế hoạch với xử lý khẩn cấp khi CA hoặc khóa bị xâm phạm.
7. Thiết kế kiểm thử tương thích, thu hồi, rollback và kiểm soát đường dẫn chứng chỉ.
8. Đưa ra quyết định go/no-go dựa trên bằng chứng, không chỉ dựa vào việc một kết nối thử nghiệm thành công.

Kết quả cần tạo ra là một kế hoạch thay đổi có thể được người vận hành, chủ sở hữu dịch vụ, nhóm PKI và nhóm ứng dụng cùng rà soát.

## 2. Kịch bản mô phỏng

Một tổ chức vận hành dịch vụ xác thực đối tác và API nội bộ. Dịch vụ dùng chứng chỉ X.509 để xác thực máy chủ và client. PKI hiện tại có Root CA cũ, một Intermediate CA phát hành chứng chỉ máy chủ và client, cùng nhiều relying party lưu trust anchor cũ.

Tổ chức chuẩn bị ba thay đổi:

- Một số chứng chỉ máy chủ sắp hết hạn và cần gia hạn.
- Một nhóm workload cần thay khóa do chính sách định kỳ; một credential khác cần rekey vì có nghi ngờ khóa riêng không còn được bảo vệ đúng.
- Root CA cũ sẽ được thay bằng Root CA mới do thay đổi thuật toán, quy trình quản trị và phạm vi tin cậy.

Các thành phần tham gia:

| Thành phần | Vai trò trong mô phỏng |
|---|---|
| Root CA cũ | Trust anchor đang được relying party chấp nhận |
| Root CA mới | Trust anchor dự kiến dùng trong tương lai |
| Intermediate CA | Phát hành chứng chỉ leaf theo profile được phê duyệt |
| Dịch vụ xác thực | Trình server certificate và có thể yêu cầu client certificate |
| Workload đối tác | Client dùng certificate để kết nối |
| Relying party | Client, server, gateway hoặc thiết bị kiểm tra chain |
| Chủ sở hữu dịch vụ | Phê duyệt thời điểm và tác động vận hành |
| Nhóm PKI | Quản lý CA, profile, cấp phát, thu hồi và trust bundle |
| Nhóm vận hành | Triển khai chứng chỉ, theo dõi và khôi phục |

### Trạng thái ban đầu

| Thuộc tính | Giá trị mô phỏng |
|---|---|
| Trust anchor đang dùng | Root CA R0 |
| Intermediate hiện tại | ICA-0 |
| Server certificate | SVC-OLD, issuer ICA-0, sắp hết hạn |
| Client certificate | CLIENT-OLD, issuer ICA-0, còn hạn |
| Khóa của SVC-OLD | KEY-SVC-0 |
| Khóa của CLIENT-OLD | KEY-CLIENT-0 |
| Trust store của relying party | Chỉ có R0 |
| Trạng thái CRL/OCSP | Đang hoạt động |
| Mức sẵn sàng | Dịch vụ phải duy trì kết nối trong quá trình chuyển đổi |

Các tên R0, ICA-0, SVC-OLD và KEY-SVC-0 chỉ là mã định danh giả lập để làm rõ các bước.

## 3. Bước 1 — Kiểm kê trước khi thay đổi

Không bắt đầu bằng việc phát hành chứng chỉ mới. Trước tiên, hãy xác định những thành phần nào đang phụ thuộc vào chứng chỉ và trust anchor hiện tại.

Inventory tối thiểu cần ghi:

| Trường | Nội dung cần thu thập |
|---|---|
| Principal / chủ thể | Dịch vụ, workload, thiết bị hoặc tổ chức được đại diện |
| Credential ID | Mã định danh nội bộ của chứng chỉ |
| Issuer | CA phát hành và chuỗi trung gian |
| Serial number | Serial trong phạm vi issuer |
| Certificate fingerprint | Nhận diện bản chứng chỉ |
| SPKI fingerprint | Nhận diện khóa công khai |
| SAN / định danh | DNS, IP, URI hoặc định danh theo profile |
| EKU / Key Usage | Mục đích được phép |
| Not Before / Not After | Khoảng thời gian hiệu lực |
| CRL / OCSP source | Nguồn kiểm tra trạng thái |
| Trust anchor | Root hoặc trust anchor mà relying party đang dùng |
| Điểm triển khai | Endpoint, node, gateway, thiết bị hoặc kho credential |
| Chủ sở hữu | Nhóm chịu trách nhiệm |
| Mức quan trọng | Mức ảnh hưởng nếu kết nối gián đoạn |

### Bài tập 1A: tìm phụ thuộc

Hãy liệt kê mọi relying party xác minh chứng chỉ của dịch vụ. Bao gồm cả client trực tiếp, gateway, proxy, thiết bị, tác vụ nền, môi trường dự phòng và hệ thống phục hồi.

Đối với mỗi relying party, ghi:

- Trust store nằm ở đâu và ai quản lý?
- Có pin certificate hoặc pin public key không?
- Có dùng trust anchor riêng theo ứng dụng không?
- Có hỗ trợ nhiều chain hoặc nhiều root đồng thời không?
- Có kiểm tra revocation không, và hành vi khi CRL/OCSP không sẵn sàng là gì?
- Có cache intermediate hoặc trạng thái chứng chỉ không?
- Có node hoặc thiết bị ngoại tuyến sẽ cập nhật chậm không?

Không được giả định rằng cập nhật trust store ở một gateway sẽ tự cập nhật mọi ứng dụng và thiết bị khác.

### Bài tập 1B: lập bản đồ chain

Vẽ chain hiện tại:

~~~text
Relying party
    |
    v
Trust anchor: Root R0
    |
    v
Intermediate: ICA-0
    |
    v
Leaf: SVC-OLD / CLIENT-OLD
~~~

Ghi rõ thành phần nào là trust anchor, thành phần nào chỉ là intermediate hỗ trợ xây dựng đường dẫn. Không nâng intermediate thành trust anchor chỉ để xử lý lỗi chain thiếu.

**Đầu ra bước 1:** inventory credential, danh sách relying party và sơ đồ chain hiện tại. Nếu không xác định được một điểm triển khai hoặc chủ sở hữu, chưa được chuyển sang giai đoạn rollout diện rộng.

## 4. Bước 2 — Phân biệt gia hạn giữ khóa và thay khóa

Gia hạn (renewal) và thay khóa (rekey) là hai quyết định khác nhau.

### Gia hạn giữ nguyên khóa

CA phát hành chứng chỉ mới với thời hạn mới nhưng giữ nguyên public key. Certificate fingerprint thay đổi vì chứng chỉ mới có serial, thời hạn hoặc nội dung khác; SPKI fingerprint vẫn giữ nguyên.

Ưu điểm:
- Có thể giảm công việc thay khóa tại các điểm triển khai.
- Có thể hỗ trợ chuyển đổi thời hạn mà không cần thay toàn bộ cấu hình khóa.

Hạn chế:
- Không loại bỏ rủi ro nếu khóa cũ đã yếu hoặc bị lộ.
- Khóa tiếp tục được dùng lâu hơn.
- Một khóa xuất hiện trong nhiều chứng chỉ làm tăng phạm vi ảnh hưởng nếu khóa bị xâm phạm.

### Gia hạn kèm rekey

Chủ thể tạo cặp khóa mới và gửi yêu cầu cấp chứng chỉ mới. Certificate fingerprint và SPKI fingerprint đều thay đổi.

Ưu điểm:
- Tạo ranh giới mật mã mới.
- Có thể thay thuật toán hoặc mức bảo vệ khóa.
- Hạn chế phụ thuộc vào khóa cũ.

Hạn chế:
- Cần cập nhật nơi lưu và sử dụng khóa.
- Có thể cần cập nhật HSM, thiết bị, workload, pinning hoặc cấu hình.
- Cần quản lý giai đoạn overlap và thu hồi credential cũ.

| Thuộc tính | Renewal giữ khóa | Renewal kèm rekey |
|---|---|---|
| Certificate fingerprint | Thay đổi | Thay đổi |
| SPKI fingerprint | Giữ nguyên | Thay đổi |
| Khóa riêng | Tiếp tục dùng khóa cũ | Tạo khóa riêng mới |
| Mục tiêu chính | Gia hạn thời hạn | Gia hạn và thay nền tảng khóa |
| Phù hợp khi | Khóa vẫn được đánh giá an toàn và policy cho phép | Đến kỳ xoay khóa hoặc cần thay thuật toán/mức bảo vệ |
| Nếu khóa nghi bị lộ | Không phù hợp | Cần rekey và xử lý mọi credential liên quan |

### Bài tập 2: chọn phương án

Đánh giá ba trường hợp:

1. SVC-OLD còn vài ngày hiệu lực; KEY-SVC-0 được bảo vệ tốt, không có dấu hiệu xâm phạm và policy cho phép giữ khóa.
2. CLIENT-OLD đến kỳ xoay khóa định kỳ; workload có thể tạo khóa mới và cập nhật trong cửa sổ bảo trì.
3. Một khóa riêng bị nghi đã được sao chép khỏi vùng bảo vệ.

Với mỗi trường hợp, ghi lựa chọn renewal hoặc rekey, lý do, rủi ro và các chứng chỉ khác có thể dùng cùng SPKI.

**Quy tắc quan trọng:** nếu khóa bị nghi xâm phạm, không cấp chứng chỉ mới với cùng public key để coi như đã khắc phục. Cần tạo cặp khóa mới và rà soát mọi chứng chỉ chứa khóa công khai cũ.

## 5. Bước 3 — Lập kế hoạch cấp chứng chỉ mới

Trước khi yêu cầu cấp chứng chỉ, xác nhận profile và danh tính.

Checklist cho leaf certificate mới:

- Chủ thể và principal có đúng không?
- SAN có đúng định danh mà relying party sẽ xác minh không?
- EKU và Key Usage có phù hợp vai trò không?
- Issuer và Certificate Policies có được relying party chấp nhận không?
- Thuật toán và kích thước khóa đáp ứng chính sách không?
- Khóa riêng được tạo và bảo vệ ở đâu?
- Có cần HSM hoặc thiết bị bảo vệ khóa không?
- Thời hạn có phù hợp với khả năng làm mới và giám sát không?
- CRL Distribution Point hoặc OCSP responder có sẵn không?
- Credential ID và SPKI fingerprint đã được ghi vào inventory chưa?

### Cấp chứng chỉ mới trong kịch bản

Giả sử tổ chức quyết định:
- SVC-NEW được cấp cho dịch vụ, dùng KEY-SVC-1 mới.
- CLIENT-NEW được cấp cho workload đối tác, dùng KEY-CLIENT-1 mới.
- Cả hai được phát hành bởi ICA-0 trong giai đoạn đầu để tách riêng thay đổi leaf khỏi thay đổi trust anchor.

Chain tạm thời:

~~~text
Relying party (tin R0)
    |
    v
Root R0
    |
    v
ICA-0
    |
    +--> SVC-NEW / KEY-SVC-1
    |
    +--> CLIENT-NEW / KEY-CLIENT-1
~~~

Việc giữ nguyên ICA-0 trong giai đoạn đầu giúp giảm số biến thay đổi cùng lúc. Nếu vừa thay leaf, vừa thay intermediate, vừa thay root trong cùng một bước, lỗi tương thích sẽ khó xác định nguyên nhân.

### Bài tập 3: tạo kế hoạch phát hành

Lập một phiếu phát hành cho SVC-NEW và CLIENT-NEW. Không ghi khóa riêng hoặc bí mật vào tài liệu. Ghi fingerprint công khai, issuer, SAN, EKU, thời hạn, chủ sở hữu và điểm triển khai.

## 6. Bước 4 — Thiết kế cửa sổ overlap

Trong chuyển đổi có kế hoạch, credential cũ và mới có thể cùng hợp lệ trong một khoảng thời gian. Overlap giúp các relying party chuyển đổi theo nhịp khác nhau.

Một timeline minh họa:

~~~text
Giai đoạn A       Giai đoạn B          Giai đoạn C          Giai đoạn D
Chuẩn bị          Cài credential mới  Chuyển traffic        Kết thúc overlap
    |                    |                   |                      |
    v                    v                   v                      v
Kiểm kê          Thử nghiệm node       Theo dõi lỗi          Ngừng credential cũ
Cấp chứng chỉ    Cập nhật cache        Chuyển từng nhóm      Thu hồi/gỡ bỏ
Kiểm tra chain   Xác minh mới           Đối soát inventory    Đóng thay đổi
~~~

Overlap phải có:
- Thời điểm bắt đầu và kết thúc.
- Chủ sở hữu và người phê duyệt.
- Credential nào được chấp nhận trong giai đoạn này.
- Relying party nào đã cập nhật.
- Cách phát hiện credential cũ vẫn đang được dùng.
- Điều kiện dừng rollout.
- Điều kiện rollback.
- Kế hoạch thu hồi và gỡ credential cũ.

Không để overlap vô thời hạn. Nếu không biết còn node nào dùng chứng chỉ cũ, hãy tìm nguyên nhân và xác định chủ sở hữu trước khi gia hạn ngoại lệ.

### Bài tập 4: đặt điều kiện chuyển giai đoạn

Viết điều kiện để chuyển từ “cài credential mới” sang “chuyển traffic”. Ví dụ:
- Tất cả node thử nghiệm xác minh chain mới thành công.
- SAN và EKU đúng.
- CRL/OCSP hoạt động.
- Không có lỗi handshake vượt ngưỡng đã phê duyệt.
- Có thể quay về credential cũ trong thời hạn overlap.
- Monitoring và audit nhận diện được credential đang dùng.

Không dùng một kết nối thử nghiệm đơn lẻ làm bằng chứng cho toàn bộ môi trường.

## 7. Bước 5 — Thay khóa có kiểm soát

Rekey cần tạo khóa mới và chuyển điểm sử dụng sang khóa đó.

Quy trình tham khảo:

1. Xác nhận principal, credential cũ và lý do rekey.
2. Tạo cặp khóa mới trong vùng bảo vệ phù hợp.
3. Không xuất hoặc truyền khóa riêng ngoài quy trình được phê duyệt.
4. Tạo CSR hoặc yêu cầu cấp phát theo profile.
5. Xác minh danh tính và quyền yêu cầu chứng chỉ.
6. Nhận chứng chỉ mới và kiểm tra nội dung.
7. Đăng ký credential mới vào inventory.
8. Cài đặt tại một nhóm node thử nghiệm.
9. Kiểm tra handshake, định danh và mục đích.
10. Mở rộng theo từng nhóm.
11. Theo dõi việc sử dụng khóa mới.
12. Ngừng chấp nhận credential cũ khi đủ điều kiện.
13. Thu hồi credential cũ nếu policy hoặc sự kiện yêu cầu.
14. Gỡ khóa cũ khỏi nơi triển khai theo quy trình lưu giữ/xóa an toàn.
15. Xác nhận không còn phụ thuộc vào khóa cũ.

### Câu hỏi thiết kế

- Có chứng chỉ nào khác dùng cùng SPKI với khóa cũ không?
- Có thiết bị ngoại tuyến hoặc node dự phòng chưa cập nhật không?
- Khóa mới có mức bảo vệ tương đương hoặc tốt hơn không?
- Có cần thay đổi pinning hoặc danh sách khóa được chấp nhận không?
- Khi node chưa cập nhật, nó có thể tiếp tục dùng credential cũ không?
- Nếu khóa cũ bị lộ, có thể chặn ngay mọi phiên và credential liên quan không?

### Phân biệt rotation định kỳ và rekey khẩn cấp

| Yếu tố | Rotation định kỳ | Rekey khẩn cấp do nghi xâm phạm |
|---|---|---|
| Mục tiêu | Giảm thời gian sử dụng khóa | Loại bỏ khóa không còn đáng tin |
| Overlap | Có thể cho phép ngắn hạn theo kế hoạch | Phải hạn chế; không duy trì khóa bị xâm phạm để tiện chuyển đổi |
| Credential cũ | Ngừng theo lịch | Chặn và thu hồi nhanh |
| Phiên hiện tại | Có thể tiếp tục theo policy | Cần đóng phiên liên quan khi có rủi ro |
| Truyền thông | Theo lịch thay đổi | Quy trình ứng phó sự cố |
| Bằng chứng | Kiểm thử rollout | Phạm vi ảnh hưởng, containment và xác nhận chặn |

Nếu khóa bị xâm phạm, availability không phải lý do để tiếp tục chấp nhận credential nguy hiểm mà không có đánh giá và phê duyệt ngoại lệ.

## 8. Bước 6 — Chuyển đổi trust anchor

Thay trust anchor là thay đổi phạm vi tin cậy ở phía relying party. Nó khác với thay leaf certificate hoặc intermediate.

Trong kịch bản:
- Root R0 hiện được relying party tin.
- Root R1 là trust anchor mới.
- Intermediate mới ICA-1 sẽ được ký bởi R1.
- Leaf mới sẽ được cấp dưới ICA-1.

Chain đích:

~~~text
Relying party (tin R1)
    |
    v
Root R1
    |
    v
ICA-1
    |
    v
Leaf mới
~~~

### Trình tự chuyển đổi có kế hoạch

Một phương án thường dùng là giai đoạn dual trust có giới hạn:

**Giai đoạn 1 — Xác minh Root R1**

- Nhận chứng chỉ hoặc dữ liệu trust anchor R1 qua kênh được phê duyệt.
- Xác minh fingerprint qua kênh độc lập.
- Kiểm tra Subject, public key, thuật toán, Basic Constraints và Key Usage.
- Xác nhận đúng root dự kiến, không nhầm intermediate.
- Phê duyệt bởi chủ sở hữu PKI và bảo mật.

Chữ ký tự ký của root không tự chứng minh nguồn gốc đáng tin. Fingerprint và nguồn phân phối phải được xác minh độc lập.

**Giai đoạn 2 — Phân phối R1 trước khi dùng chain mới**

- Thêm R1 vào trust store của relying party theo rollout có kiểm soát.
- Trong giai đoạn overlap, relying party có thể tin cả R0 và R1 nếu policy cho phép.
- Xác nhận từng nhóm client, gateway, thiết bị và node đã nhận trust bundle mới.
- Theo dõi lỗi phân phối và node ngoại tuyến.

**Giai đoạn 3 — Phát hành và thử nghiệm chain mới**

- Phát hành ICA-1 dưới R1.
- Phát hành leaf mới dưới ICA-1.
- Kiểm tra chain, Name Constraints, policy, EKU, SAN, thời hạn và revocation.
- Kiểm tra path building trên các relying party đại diện.
- Nếu có cross-signing hoặc alternate chain, xác nhận implementation thực sự chọn đường dẫn mong muốn.

**Giai đoạn 4 — Chuyển dịch vụ**

- Cài leaf mới tại nhóm thử nghiệm.
- Xác minh client có trust R1.
- Chuyển từng nhóm node hoặc endpoint.
- Theo dõi handshake, lỗi path validation, trạng thái thu hồi và traffic.
- Chỉ mở rộng khi đạt tiêu chí đã thống nhất.

**Giai đoạn 5 — Gỡ R0**

- Xác nhận không còn leaf hoặc intermediate hợp lệ phụ thuộc R0.
- Xác nhận relying party đã cập nhật.
- Xác nhận hệ thống dự phòng, thiết bị ngoại tuyến và quy trình khôi phục.
- Gỡ R0 theo lịch được phê duyệt.
- Kiểm tra chứng chỉ chỉ được tin qua R1.
- Đóng thay đổi và lưu bằng chứng.

### Vì sao phải cài trust anchor mới trước?

Nếu server bắt đầu trình chain dưới R1 trước khi client tin R1, client có thể từ chối chain dù chứng chỉ leaf và chữ ký đều hợp lệ. Trình tự “phân phối trust trước, chuyển chain sau” giảm lỗi này.

Dual trust mở rộng tạm thời tập CA được chấp nhận. Vì vậy, cần giới hạn thời gian, phạm vi ứng dụng và điều kiện gỡ root cũ. Không nên giữ cả hai root mãi chỉ vì một thiết bị chưa được kiểm kê.

## 9. Cross-signing và alternate chain trong giai đoạn chuyển đổi

Cross-signing có thể hỗ trợ tương thích khi một CA mới cần được liên kết với trust anchor cũ trong giai đoạn chuyển đổi. Tuy nhiên, nó tạo thêm đường dẫn chứng chỉ và có thể khiến các implementation xây dựng chain khác nhau.

Cần xác minh:
- Certificate issuer và subject của từng CA.
- Public key và SPKI của CA liên quan.
- Basic Constraints, path length và Name Constraints.
- Authority Key Identifier và Subject Key Identifier.
- Certificate Policies và thuật toán.
- Relying party chọn chain nào khi có nhiều đường dẫn.
- Intermediate cache có thể giữ bản cũ hay không.
- Khi nào cross-certificate hết hạn hoặc bị gỡ.

Không giả định rằng mọi client đều chọn cùng một alternate chain. Hãy kiểm thử bằng các loại relying party thực tế và ghi nhận chain được xây dựng.

Cross-signing không biến một CA bị xâm phạm thành đáng tin. Nếu root hoặc khóa CA cũ bị xâm phạm, giữ đường dẫn cross-signing về root đó có thể duy trì rủi ro. Khi đó cần phương án containment và chuyển trust khẩn cấp, không dùng quy trình overlap thông thường.

## 10. Kiểm soát rollback và điều kiện dừng

Rollback cần được thiết kế trước khi rollout. Nhưng không phải mọi thay đổi đều có thể quay lại trạng thái cũ an toàn.

### Rollback có thể phù hợp khi

- Chứng chỉ mới có lỗi cấu hình nhưng khóa cũ vẫn được đánh giá an toàn.
- Một nhóm relying party chưa tương thích với chain mới.
- Lỗi triển khai làm dịch vụ không thể khởi động.
- Có thể quay lại credential cũ trong thời hạn overlap đã phê duyệt.

### Không nên rollback mù quáng khi

- Khóa cũ bị nghi hoặc xác nhận xâm phạm.
- CA cũ bị xâm phạm.
- Trust anchor cũ đã bị gỡ vì lý do bảo mật.
- Credential cũ bị cấp sai danh tính hoặc mục đích.
- Chính sách đã yêu cầu chặn khẩn cấp.

Trong các trường hợp này, rollback có thể khôi phục đúng đường tấn công mà tổ chức đang cố loại bỏ.

### Ma trận quyết định

| Lỗi | Có thể rollback? | Điều kiện |
|---|---|---|
| SAN của leaf mới sai | Có thể | Khóa và credential cũ vẫn an toàn; chưa hết hạn |
| Intermediate mới thiếu extension | Có thể | Chain cũ vẫn được phép và còn tin cậy |
| Một client chưa nhận R1 | Có thể tạm dừng rollout | Chỉ trong thời gian dual trust đã phê duyệt |
| Root R0 bị xâm phạm | Không quay lại trust R0 | Chuyển sang containment và trust mới |
| Khóa leaf cũ bị lộ | Không tiếp tục dùng khóa cũ | Rekey, revoke và chặn phiên |
| CRL/OCSP của chain mới chưa sẵn sàng | Tạm dừng chuyển traffic | Không bỏ kiểm tra revocation để hoàn tất rollout |
| Một node chưa cập nhật | Có thể giữ node ngoài traffic | Không mở đường xác thực yếu cho node đó |

## 11. Bước 7 — Kiểm thử trước, trong và sau chuyển đổi

Kiểm thử phải chứng minh cả đường thành công và đường từ chối. Cần kiểm tra từng lớp riêng: leaf, key pair, intermediate, trust anchor, revocation và application identity.

### Kiểm thử leaf certificate

- SAN đúng với định danh tham chiếu.
- EKU và Key Usage đúng mục đích.
- Thời hạn hợp lệ.
- Chữ ký và chain hợp lệ.
- CRL/OCSP có thể kiểm tra.
- Private key tương ứng hoạt động và được bảo vệ.
- Credential mới được ánh xạ đúng principal.

### Kiểm thử key rotation

- SPKI mới khác SPKI cũ khi yêu cầu rekey.
- Không còn endpoint dùng khóa cũ sau khi đóng giai đoạn overlap.
- Credential dùng cùng SPKI cũ đã được inventory và xử lý.
- Khóa riêng không xuất hiện trong log hoặc bản sao không được phép.
- Một credential bị thu hồi không làm nhầm trạng thái các credential khác.

### Kiểm thử trust anchor

- R1 được xác minh qua fingerprint độc lập.
- Relying party đã nhận R1 trước khi chain mới được trình.
- Chain mới được xây dựng đúng trên R1.
- Chain cũ vẫn hoạt động trong thời gian overlap nếu policy cho phép.
- Sau khi gỡ R0, chain chỉ dựa vào R0 bị từ chối.
- Không có intermediate bị vô tình nâng thành trust anchor.
- Cross-signing và alternate chain được kiểm tra trên các implementation thực tế.

## 12. Ma trận kiểm thử tổng hợp

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| T01 | Gia hạn giữ nguyên khóa | Certificate fingerprint mới, SPKI không đổi; principal giữ nguyên nếu policy cho phép |
| T02 | Gia hạn kèm rekey | Certificate fingerprint và SPKI thay đổi; credential mới được đăng ký |
| T03 | Chứng chỉ mới sai SAN | Relying party từ chối định danh |
| T04 | Chứng chỉ mới sai EKU | Từ chối sử dụng cho mục đích không phù hợp |
| T05 | Chứng chỉ mới hết hạn hoặc chưa có hiệu lực | Từ chối |
| T06 | Khóa mới không khớp private key triển khai | Proof of possession hoặc handshake thất bại |
| T07 | Khóa cũ bị nghi lộ | Chặn credential liên quan, rekey và xử lý các chứng chỉ cùng SPKI |
| T08 | Hai credential cùng principal trong overlap | Chấp nhận theo policy, giữ credential ID riêng |
| T09 | Credential cũ sau khi hết overlap | Từ chối và ghi nhận |
| T10 | R1 chưa có trong trust store | Chain mới bị từ chối |
| T11 | R1 được cài trước, chain mới hợp lệ | Relying party xác minh thành công |
| T12 | Root fingerprint không khớp | Không cài đặt trust anchor |
| T13 | Chain mới sai intermediate | Path validation thất bại |
| T14 | Name Constraints bị vi phạm | Chain bị từ chối |
| T15 | CRL/OCSP không sẵn sàng | Áp dụng chính sách freshness; không mặc định trạng thái good |
| T16 | Root R0 bị gỡ sau chuyển đổi | Chain chỉ dựa trên R0 bị từ chối |
| T17 | Node ngoại tuyến chưa nhận R1 | Không đưa node vào traffic chain mới |
| T18 | Alternate chain được trình | Relying party xây dựng đúng đường dẫn theo policy |
| T19 | Intermediate cũ còn trong cache | Kiểm tra path building và phiên bản; không dùng sai chain |
| T20 | Rollback do lỗi triển khai | Chỉ quay lại credential cũ nếu chưa bị xâm phạm và còn được policy cho phép |
| T21 | Rollback sau sự cố khóa | Không chấp nhận khóa cũ; tiếp tục containment |
| T22 | Một relying party bị bỏ sót | Phát hiện qua inventory, telemetry hoặc kiểm thử trước khi gỡ root cũ |
| T23 | Server farm có node chưa đồng bộ | Node chưa đạt điều kiện không nhận traffic |
| T24 | Thiết bị phục hồi dùng trust store cũ | Phát hiện và cập nhật trước khi đưa vào hoạt động |

Mỗi ca kiểm thử cần có người thực hiện, môi trường, bằng chứng, kết quả thực tế, kết quả mong đợi và quyết định xử lý lỗi.

## 13. Bài tập tình huống tổng hợp

Hãy dùng các dữ kiện sau để lập kế hoạch chuyển đổi:

- Relying party hiện chỉ tin Root R0.
- Dịch vụ có SVC-OLD sắp hết hạn, dùng KEY-SVC-0.
- Workload đối tác có CLIENT-OLD, cần thay khóa theo lịch.
- Một credential khác dùng KEY-CLIENT-0 và có dấu hiệu bị lộ.
- Root R1 đã được tạo nhưng chưa được phân phối.
- Một số thiết bị quản trị chỉ đồng bộ trust bundle theo đợt.
- Dịch vụ phải duy trì hoạt động trong thời gian chuyển đổi.
- Chính sách yêu cầu kiểm tra trạng thái thu hồi.

### Nhiệm vụ A — Phân loại sự kiện

Với từng credential, xác định:
- Renewal giữ khóa hay rekey?
- Có được phép overlap không?
- Có cần revoke ngay không?
- Có credential nào khác dùng cùng SPKI không?
- Principal có giữ nguyên hay cần vô hiệu hóa?

### Nhiệm vụ B — Thiết kế thứ tự triển khai

Sắp xếp các hoạt động:
- Kiểm kê relying party.
- Xác minh fingerprint R1.
- Phân phối R1.
- Phát hành ICA-1 và leaf mới.
- Kiểm thử chain.
- Chuyển traffic.
- Ngừng credential cũ.
- Gỡ R0.
- Thu hồi credential có khóa bị lộ.

Giải thích vì sao thứ tự đó giảm rủi ro. Đặc biệt, xử lý riêng credential bị lộ: không được giữ nó trong overlap thông thường chỉ để dễ triển khai.

### Nhiệm vụ C — Xác định điều kiện go/no-go

Viết tối thiểu năm điều kiện bắt buộc trước khi chuyển traffic, ví dụ:
- Fingerprint trust anchor được xác minh độc lập.
- Relying party mục tiêu đã nhận trust bundle mới.
- Chain mới và revocation đã được kiểm tra.
- Credential mới được triển khai và thử nghiệm.
- Không còn lỗi định danh hoặc EKU.
- Có phương án xử lý node ngoại tuyến.
- Monitoring có thể phân biệt credential cũ và mới.

### Nhiệm vụ D — Thiết kế rollback

Đưa ra hai kế hoạch:
1. Rollback do lỗi kỹ thuật khi credential cũ vẫn an toàn.
2. Containment khi khóa hoặc CA cũ bị xâm phạm.

Nêu rõ trường hợp nào không được quay lại trust cũ và cách duy trì dịch vụ mà không mở rộng trust ngoài kiểm soát.

### Nhiệm vụ E — Viết kế hoạch truyền thông và trách nhiệm

Xác định ai thông báo cho relying party, ai xác minh trust bundle, ai phê duyệt chuyển traffic, ai theo dõi lỗi và ai xác nhận gỡ credential cũ. Với đối tác, quy định kênh thông báo và thời điểm hoàn tất cập nhật.

## 14. Mẫu kế hoạch thay đổi

Có thể dùng mẫu sau cho một đợt chuyển đổi thực tế:

| Hạng mục | Giá trị cần điền |
|---|---|
| Change ID | Mã thay đổi |
| Mục tiêu | Renewal, rekey, CA rollover hoặc trust anchor migration |
| Phạm vi dịch vụ | Endpoint, workload, thiết bị và môi trường |
| Principal | Chủ thể được đại diện |
| Credential cũ | ID, issuer, serial, fingerprint |
| SPKI cũ | Fingerprint khóa công khai |
| Credential mới | ID, issuer, serial, fingerprint |
| SPKI mới | Fingerprint khóa công khai |
| Trust anchor cũ/mới | Fingerprint và nguồn xác minh |
| Relying party | Danh sách và chủ sở hữu |
| Overlap | Bắt đầu, kết thúc và điều kiện |
| Revocation | Cơ chế, freshness và người chịu trách nhiệm |
| Kiểm thử | Danh sách ca, người thực hiện và bằng chứng |
| Go/no-go | Người phê duyệt và điều kiện |
| Rollback/containment | Phạm vi, điều kiện và giới hạn |
| Monitoring | Chỉ số, cảnh báo và thời gian theo dõi |
| Kết thúc | Bằng chứng gỡ credential/root cũ |

Không ghi khóa riêng, passphrase hoặc dữ liệu bí mật vào change record. Chỉ lưu định danh và fingerprint công khai cần cho kiểm toán.

## 15. Tiêu chí đánh giá thiết kế

Một kế hoạch tốt cần đáp ứng các tiêu chí:

| Tiêu chí | Đạt khi |
|---|---|
| Inventory | Xác định được mọi credential, key, issuer, relying party và điểm triển khai quan trọng |
| Phân loại thay đổi | Không nhầm renewal giữ khóa với rekey |
| Bảo vệ khóa | Khóa mới được tạo và lưu theo yêu cầu; khóa nghi lộ bị loại khỏi sử dụng |
| Trust anchor | Fingerprint được xác minh độc lập và phân phối trước khi dùng chain mới |
| Chain validation | Path, SAN, EKU, Name Constraints, policy và thời hạn được kiểm tra |
| Overlap | Có giới hạn thời gian, chủ sở hữu và điều kiện kết thúc |
| Revocation | Trạng thái thu hồi và freshness được kiểm tra; không bỏ qua khi lỗi |
| Rollback | Không quay lại credential hoặc CA bị xâm phạm |
| Tương thích | Các relying party thực tế đã được kiểm thử |
| Quan sát | Có telemetry để biết credential và chain nào đang được dùng |
| Nghiệm thu | Có bằng chứng gỡ credential cũ và hoàn tất chuyển đổi |

### Tự đánh giá

Hãy tự trả lời:

1. Nếu certificate fingerprint thay đổi nhưng SPKI giữ nguyên, bạn kết luận điều gì?
2. Nếu SPKI thay đổi, những thành phần nào phải được cập nhật?
3. Tại sao cần phân phối R1 trước khi server trình chain mới?
4. Khi nào dual trust trở thành rủi ro?
5. Vì sao cross-signing không bảo đảm mọi client xây cùng một chain?
6. Khi khóa cũ bị lộ, tại sao không thể dùng rollback thông thường?
7. Làm sao biết một thiết bị ngoại tuyến vẫn tin R0?
8. Khi nào cần thu hồi credential cũ và khi nào chỉ cần ngừng triển khai?
9. Làm sao chứng minh mọi relying party đã chuyển sang R1?
10. Bằng chứng nào đủ để đóng change record?

## 16. Những sai lầm thường gặp trong rollover

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Gia hạn nhưng giữ khóa đã bị nghi lộ | Credential mới vẫn dựa trên khóa không an toàn | Rekey và xử lý mọi chứng chỉ cùng SPKI |
| Thay leaf trước khi relying party tin root mới | Handshake thất bại do chain không được tin | Phân phối và xác minh trust anchor trước |
| Gỡ root cũ quá sớm | Thiết bị hoặc client chưa cập nhật bị gián đoạn | Dùng inventory, telemetry và điều kiện gỡ rõ |
| Giữ dual trust vô thời hạn | Phạm vi CA được tin rộng hơn cần thiết | Đặt hạn và xác nhận gỡ root cũ |
| Chỉ kiểm tra một client | Bỏ sót implementation hoặc trust store khác | Kiểm thử nhiều loại relying party |
| Không kiểm tra intermediate cache | Client có thể xây chain cũ hoặc sai | Quản lý cache và kiểm tra path thực tế |
| Coi cross-signing là tương thích tuyệt đối | Một số client chọn chain khác dự kiến | Kiểm thử path building trên implementation thực |
| Thu hồi serial nhưng bỏ sót chứng chỉ cùng khóa | Khóa bị lộ vẫn được dùng qua chứng chỉ khác | Inventory theo SPKI |
| Rollback sau khi CA bị xâm phạm | Khôi phục điểm tin cậy không còn an toàn | Containment, thay trust anchor và reissue |
| Không ghi nhận credential đang được dùng | Không biết node nào còn phụ thuộc chứng chỉ cũ | Telemetry theo credential ID/fingerprint |
| Bỏ qua CRL/OCSP trong lúc rollout | Chấp nhận credential đã thu hồi | Giữ nguyên kiểm tra trạng thái theo policy |
| Không có chủ sở hữu cho thiết bị ngoại tuyến | Trust cũ tồn tại không kiểm soát | Gán owner và điều kiện cập nhật/loại bỏ |

## 17. Checklist nghiệm thu cuối cùng

Chỉ đóng thay đổi khi đã xác nhận:

1. Tất cả credential trong phạm vi có owner và trạng thái.
2. Renewal và rekey được phân loại đúng.
3. Khóa mới được tạo, bảo vệ và triển khai thành công.
4. Mọi credential dùng khóa cũ đã được xác định.
5. Chứng chỉ mới có SAN, EKU, Key Usage, thời hạn và issuer đúng.
6. Trust anchor mới đã được xác minh qua kênh độc lập.
7. Relying party cần thiết đã nhận trust anchor mới.
8. Chain mới được kiểm thử trên các implementation thực tế.
9. CRL/OCSP và freshness hoạt động.
10. Overlap có thời hạn và được theo dõi.
11. Không còn traffic hợp lệ phụ thuộc credential cũ ngoài ngoại lệ được phê duyệt.
12. Credential cũ đã được thu hồi, hết hạn hoặc ngừng chấp nhận theo kế hoạch.
13. Root cũ chỉ được gỡ sau khi xác nhận không còn phụ thuộc, trừ trường hợp phải loại bỏ khẩn cấp.
14. Không có đường rollback về khóa hoặc CA đã xâm phạm.
15. Log và change record lưu đủ bằng chứng, không chứa bí mật.
16. Chủ sở hữu dịch vụ, PKI và vận hành đã xác nhận hoàn tất.

## Kết luận

Gia hạn chứng chỉ, thay khóa và chuyển trust anchor là ba thay đổi liên quan nhưng có phạm vi khác nhau. Renewal có thể giữ nguyên khóa; rekey tạo khóa mới; trust anchor migration thay đổi tập điểm tin cậy của relying party. Cần kiểm kê phụ thuộc, xác minh profile và fingerprint, thiết kế overlap có giới hạn, phân phối trust mới trước khi dùng chain mới và chỉ gỡ trust cũ khi có bằng chứng chuyển đổi hoàn tất.

Khi khóa hoặc CA bị xâm phạm, quy trình phải chuyển từ rollover có kế hoạch sang containment và thay credential/trust khẩn cấp. Rollback chỉ được phép khi trạng thái cũ vẫn an toàn. Một kế hoạch tốt kết thúc bằng bằng chứng rằng mọi relying party đã chuyển đúng, credential cũ không còn được chấp nhận ngoài ngoại lệ có kiểm soát và trạng thái thu hồi vẫn được kiểm tra trong toàn bộ quá trình.
