# Chuyển trách nhiệm rõ ràng khi cảnh báo thuộc đội khác

Trong **DEVOPS_ALERTING_STRATEGY**, một cảnh báo đôi khi được phát hiện bởi đội đang trực nhưng nguyên nhân hoặc thành phần cần xử lý lại thuộc đội khác. Ví dụ, đội Checkout nhận page vì API thanh toán timeout, nhưng bằng chứng cho thấy dependency Payment Gateway đang lỗi. Việc chuyển trách nhiệm cần bảo đảm đội phù hợp tiếp nhận nhanh, hiểu đủ bối cảnh và biết hành động tiếp theo.

Nguyên tắc quan trọng là **không coi việc chuyển tiếp một notification là đã bàn giao sự cố**. Đội đang giữ trách nhiệm phải duy trì điều phối cho tới khi đội nhận xác nhận tiếp quản, hoặc một incident commander chỉ định rõ người chịu trách nhiệm. Trong lúc chờ ACK, cần tiếp tục giảm thiểu tác động trong phạm vi quyền hạn và giữ escalation hoạt động.

## 1. Phân biệt đội phát hiện, đội sở hữu và đội hỗ trợ

Một alert có thể đi qua nhiều đội với vai trò khác nhau:

| Vai trò | Trách nhiệm |
|---|---|
| Đội phát hiện (detecting team) | Nhận page đầu tiên, xác minh tín hiệu, đánh giá tác động ban đầu và mở kênh điều phối |
| Đội sở hữu dịch vụ (service owner) | Chịu trách nhiệm vận hành dịch vụ và quyết định khắc phục trong phạm vi dịch vụ đó |
| Đội sở hữu dependency/component | Điều tra và xử lý thành phần chuyên biệt như database, network, identity hoặc payment gateway |
| Đội hỗ trợ (supporting team) | Cung cấp chuyên môn hoặc thực hiện một phần công việc mà không nhất thiết nhận quyền điều phối incident |
| Incident commander (IC) | Điều phối nhiều đội, thống nhất ưu tiên, phân công nhiệm vụ và duy trì bức tranh chung |

Các vai trò này có thể thuộc những đội khác nhau. Đội phát hiện không nhất thiết là đội chịu trách nhiệm sửa lỗi; đội sở hữu một dependency cũng không mặc nhiên trở thành incident commander. Hãy xác định rõ ai đang điều phối và ai đang chịu trách nhiệm cho từng hành động.

## 2. Khi nào cần chuyển trách nhiệm?

Không chuyển chỉ vì một alert có tên thành phần của đội khác. Trước khi handoff, hãy kiểm tra bằng chứng và phân biệt triệu chứng với nguyên nhân:

- Alert đang mô tả triệu chứng ở dịch vụ nào và người dùng đang bị ảnh hưởng ra sao?
- Có bằng chứng nào chỉ ra dependency hoặc component thuộc đội khác?
- Service catalog, ownership metadata, runbook hoặc sơ đồ dependency xác định owner nào?
- Đội hiện tại có thể thực hiện biện pháp giảm thiểu an toàn hay cần đội chuyên trách?
- Mức độ khẩn cấp có yêu cầu gọi đội nhận ngay hay có thể tạo ticket theo giờ làm việc?

Ví dụ, Checkout API có tỷ lệ timeout tăng và trace cho thấy thời gian chờ tập trung ở Payment Gateway. Đây là bằng chứng đủ để mời đội Payment điều tra dependency. Tuy nhiên, nếu chưa xác minh được lỗi nằm ở Gateway, hãy mô tả đó là giả thuyết và giữ đội Checkout tham gia cho tới khi có kết luận.

Nếu alert chỉ là cảnh báo hạ tầng không có tác động người dùng và không cần hành động ngay, có thể tạo ticket cho owner phù hợp. Nếu giao dịch cốt lõi đang thất bại, phải page đội nhận theo chính sách trực thay vì chỉ chuyển ticket.

## 3. Xác minh ownership trước khi gọi đội khác

Ưu tiên nguồn ownership chính thức và có thể cập nhật:

1. Service catalog hoặc danh mục ownership của tổ chức.
2. Labels `service`, `team`, `component`, `environment` trên alert.
3. Runbook của dịch vụ và dependency map.
4. Route/receiver và lịch trực đã cấu hình.
5. Danh sách liên hệ dự phòng hoặc central on-call nếu metadata thiếu hoặc lỗi thời.

Không suy đoán owner từ tên repository, tên pod hoặc tên người từng sửa thành phần. Một service có thể dùng dependency do đội khác vận hành; một thành phần cũng có thể đã chuyển ownership sau khi tổ chức thay đổi.

Nếu các nguồn mâu thuẫn, ghi rõ điều chưa xác định và dùng fallback route đã được tổ chức quy định. Không để sự cố đứng yên trong lúc các đội tranh luận về sơ đồ tổ chức. Với P1/P2, gọi đội có khả năng hỗ trợ gần nhất và nhờ IC/central on-call phân xử ownership song song.

## 4. Quy trình handoff có xác nhận hai chiều

Một handoff hoàn chỉnh có các bước sau:

1. **Nhận và xác minh:** đội hiện tại xác nhận alert là thật, đánh giá mức độ và thu thập bằng chứng ban đầu.
2. **Xác định đội nhận:** tra ownership, dependency map và lịch trực; chọn đúng receiver hoặc escalation path.
3. **Liên hệ trực tiếp:** page hoặc gọi đội nhận qua kênh chính thức; mở incident chung nếu cần nhiều đội.
4. **Truyền bối cảnh:** gửi triệu chứng, phạm vi người dùng, thời điểm, bằng chứng, hành động đã thử, kết quả và rủi ro còn lại.
5. **Yêu cầu ACK tiếp quản:** người nhận xác nhận đã hiểu và nhận trách nhiệm cho phần việc hoặc toàn bộ incident. Ghi lại actor và thời điểm.
6. **Xác nhận chuyển vai trò:** thống nhất ai là primary owner, ai điều phối, ai hỗ trợ và ai gửi cập nhật tiếp theo.
7. **Duy trì hỗ trợ và escalation:** đội ban đầu tiếp tục theo dõi cho tới khi handoff được xác nhận; nếu không ACK đúng hạn, escalation theo chính sách.
8. **Ghi nhận và đóng vòng chuyển giao:** cập nhật incident timeline, owner, nhiệm vụ và thời điểm đánh giá tiếp theo.

```mermaid
flowchart TD
    A[Đội hiện tại nhận page] --> B[Xác minh tín hiệu và tác động]
    B --> C{Đội khác sở hữu phần cần xử lý?}
    C -->|Không| D[Tiếp tục xử lý theo runbook]
    C -->|Có| E[Tra ownership và route chính thức]
    E --> F[Page đội nhận, gửi context]
    F --> G{Đội nhận ACK tiếp quản?}
    G -->|Có| H[Chốt owner, IC và nhiệm vụ]
    H --> I[Cập nhật incident, tiếp tục phối hợp]
    G -->|Không| J[Giữ trách nhiệm và escalation]
    J --> F
```

ACK của đội nhận phải có nghĩa rõ ràng. “Đã thấy message” chỉ xác nhận đã đọc; “nhận điều tra Payment Gateway” xác nhận trách nhiệm cho một phần công việc; “tiếp quản incident INC-…” xác nhận nhận vai trò primary owner/IC theo thỏa thuận. Ghi rõ mức ACK để không hiểu nhầm một phản hồi xã giao là bàn giao hoàn tất.

## 5. Không bỏ trách nhiệm trong thời gian chờ đội nhận

Rủi ro lớn nhất của handoff là khoảng trống trách nhiệm: đội A nghĩ đội B đã xử lý, trong khi đội B chưa biết hoặc chưa chấp nhận. Để tránh điều này:

- Đội hiện tại tiếp tục giữ incident owner cho tới khi có ACK tiếp quản rõ ràng.
- Không resolve alert hoặc đóng incident chỉ vì đã chuyển notification.
- Nếu có thể thực hiện biện pháp an toàn trong runbook, tiếp tục giảm thiểu tác động trong lúc chờ hỗ trợ.
- Duy trì cập nhật cho người dùng/nội bộ theo vai trò đã chỉ định.
- Nếu không có phản hồi, gọi secondary on-call, escalation manager hoặc central on-call theo thời hạn.
- Khi sự cố nghiêm trọng, yêu cầu IC chỉ định một owner tạm thời thay vì chờ hai đội thống nhất hoàn toàn.

Nếu đội nhận từ chối vì không sở hữu thành phần, yêu cầu họ cung cấp owner đúng hoặc xác nhận đường chuyển tiếp. Đội hiện tại giữ trách nhiệm cho tới khi có một đội khác thực sự nhận việc; không để incident bị đẩy qua lại giữa các hàng đợi.

## 6. Nội dung tối thiểu của một handoff

Thông tin phải đủ để đội nhận bắt đầu hành động mà không cần dựng lại toàn bộ cuộc điều tra:

| Trường | Nội dung cần gửi |
|---|---|
| Incident/alert ID | Mã incident, alert name và liên kết tới notification gốc |
| Severity và trạng thái | P1/P2/P3, firing/resolved, thời hạn ACK hoặc cập nhật tiếp theo |
| Triệu chứng | Điều gì đang lỗi, metric nào vượt ngưỡng, giá trị hiện tại và cửa sổ đo |
| Tác động | Dịch vụ/luồng người dùng, vùng, tenant hoặc giao dịch bị ảnh hưởng; nêu rõ phần chưa biết |
| Thời gian | Thời điểm bắt đầu, diễn biến quan trọng và múi giờ |
| Bằng chứng | Dashboard, log/trace đã lọc dữ liệu nhạy cảm, sự kiện triển khai hoặc kiểm tra đã thực hiện |
| Giả thuyết | Nguyên nhân có khả năng và mức độ xác minh; tách riêng khỏi dữ kiện |
| Hành động đã thử | Lệnh/runbook hoặc thay đổi đã thực hiện, kết quả và tác dụng phụ |
| Rủi ro hiện tại | Điều gì có thể xấu đi, biện pháp nào không nên lặp lại, trạng thái dự phòng |
| Yêu cầu cụ thể | Đội nhận cần kiểm tra, quyết định hoặc thực hiện điều gì |
| Owner và liên hệ | Người đang điều phối, người nhận được yêu cầu ACK, kênh incident |

Không gửi token, mật khẩu, payload chứa dữ liệu cá nhân hoặc log thô không được lọc. Dùng liên kết tới hệ thống nội bộ có quyền truy cập phù hợp.

## 7. Mẫu thông điệp chuyển giao

Có thể dùng mẫu sau trong incident channel hoặc công cụ on-call:

```text
HANDOFF REQUEST — INC-2048

Severity: P1
Service affected: checkout (production, ap-southeast-1)
Current coordinator: Commerce On-call
Requested team: Payments On-call
Requested ACK: within the P1 response target

Observed impact:
Checkout payment requests are timing out. 8.2% of requests failed
in the last 5 minutes; user-level count is still being confirmed.

Evidence:
- Dashboard: <link>
- Trace sample: <link>
- Started: 10:03 UTC

Current hypothesis:
Latency is concentrated in the payment-gateway dependency.
This is not yet confirmed as root cause.

Actions already taken:
- Checked checkout API and ingress metrics.
- No rollback or traffic change performed.

Request:
Please investigate gateway health and confirm whether your team
can take ownership of the payment dependency workstream.

Until ACK:
Commerce On-call remains incident coordinator and continues monitoring.
Next update: 10:15 UTC
```

Khi đội nhận xác nhận, cập nhật lại:

```text
HANDOFF ACCEPTED — INC-2048
Receiving owner: Payments On-call / responder-1
Accepted at: 10:12 UTC
Scope accepted: payment-gateway investigation and mitigation
Incident coordinator: Commerce On-call
Next action: inspect gateway saturation and upstream error rate
Next update: 10:20 UTC
```

Hai mẫu này minh họa sự khác nhau giữa yêu cầu hỗ trợ và xác nhận tiếp nhận. Có thể chuyển toàn bộ incident cho đội mới hoặc chỉ chuyển một workstream; phải ghi rõ phạm vi đã nhận.

## 8. Phân biệt chuyển một nhiệm vụ với chuyển toàn bộ incident

Không phải mọi lần gọi đội khác đều cần chuyển primary ownership.

| Tình huống | Hình thức phù hợp | Owner sau trao đổi |
|---|---|---|
| Cần đội Database kiểm tra query chậm trong incident Checkout | Giao workstream/task cho Database | Checkout vẫn điều phối incident; Database sở hữu việc điều tra query |
| Root cause và hành động khắc phục nằm hoàn toàn trong dịch vụ Payment, đội Payment nhận tiếp quản | Chuyển primary ownership sau ACK | Payment trở thành owner; đội Checkout hỗ trợ cung cấp context |
| Sự cố ảnh hưởng nhiều dịch vụ và nhiều đội cùng tham gia | Giữ IC độc lập hoặc chỉ định IC chung | IC điều phối; mỗi đội có owner cho workstream của mình |
| Alert bị route sai do metadata lỗi nhưng service owner chưa rõ | Central on-call/fallback điều phối tìm owner | Fallback giữ trách nhiệm tới khi owner xác nhận |

Với incident liên dịch vụ, giữ một incident ID và một kênh điều phối chung. Mỗi đội nhận một nhiệm vụ có owner, đầu ra mong đợi và thời hạn cập nhật. Tránh tạo nhiều incident tách rời khiến các đội có timeline và mức độ ưu tiên khác nhau.

## 9. Xử lý khi đội nhận không phản hồi hoặc không nhận ownership

Đặt thời hạn phản hồi theo severity và chính sách trực. Khi quá hạn:

1. Gửi lại page hoặc gọi kênh thứ hai theo escalation policy.
2. Liên hệ secondary on-call hoặc team lead/on-call manager.
3. Gọi central incident response hoặc incident commander để phân công owner tạm thời.
4. Nếu có thể, tiếp tục hành động giảm thiểu an toàn trong phạm vi quyền hạn.
5. Ghi rõ đã thử liên hệ ai, lúc nào và qua kênh nào.
6. Nếu owner metadata sai, tạo follow-up để sửa service catalog và route sau sự cố.

Không dùng việc đội nhận không phản hồi làm lý do đóng page. Với P1, cần duy trì escalation cho tới khi có người nhận trách nhiệm hoặc incident commander ra quyết định điều phối khác.

Nếu đội nhận phản hồi rằng đây không phải thành phần của họ, không tranh luận kéo dài trong chat. Yêu cầu chỉ ra owner đúng hoặc chuyển tiếp trực tiếp tới owner đó, đồng thời giữ incident coordinator hiện tại cho tới khi có ACK mới.

## 10. Ghi nhận quyết định và duy trì một nguồn sự thật

Mọi lần chuyển trách nhiệm cần được ghi trong incident timeline:

- Thời điểm yêu cầu handoff và người gửi.
- Đội/người nhận và phạm vi công việc yêu cầu.
- Thời điểm ACK, người xác nhận và phạm vi đã chấp nhận.
- Thời điểm chuyển primary owner hoặc chỉ định workstream owner.
- Các hành động, quyết định và rủi ro chưa giải quyết.
- Thời điểm cập nhật tiếp theo và người chịu trách nhiệm cập nhật.

Incident record là nguồn sự thật về owner và trạng thái. Chat hoặc cuộc gọi có thể dùng để trao đổi nhanh, nhưng kết quả quyết định phải được ghi lại trong incident tool để ca trực tiếp theo không phải suy đoán.

Khi cập nhật owner, bảo đảm hệ thống notification tiếp tục route các alert liên quan tới đúng người. Nếu chuyển incident nhưng chưa cập nhật routing, page mới có thể vẫn đến đội cũ. Nếu đổi routing trước khi bàn giao incident đang mở, đội mới có thể nhận alert mà không có bối cảnh. Hai hoạt động cần được phối hợp và xác nhận.

## 11. Ví dụ xử lý một cảnh báo liên đội

Giả sử lúc 10:03 UTC, Checkout On-call nhận P1 vì tỷ lệ thanh toán timeout tăng tại một vùng:

| Thời điểm | Hành động | Trách nhiệm |
|---|---|---|
| 10:03 | Alert firing; Checkout xác nhận tác động tới giao dịch | Checkout On-call nhận incident |
| 10:06 | Trace cho thấy thời gian chờ tập trung ở Payment Gateway | Checkout ghi nhận giả thuyết và bằng chứng |
| 10:08 | Page Payments On-call, gửi dashboard/trace và yêu cầu ACK | Checkout vẫn điều phối |
| 10:11 | Payments ACK nhận workstream điều tra gateway | Payments chịu trách nhiệm điều tra gateway; Checkout giữ IC tạm thời |
| 10:15 | Payments xác nhận gateway đang quá tải, đề xuất giảm tải | Payments đề xuất mitigation; Checkout đánh giá ảnh hưởng phía API |
| 10:18 | Hai đội thực hiện biện pháp đã thống nhất | Mỗi đội thực hiện phần việc được giao |
| 10:25 | SLI phục hồi, backlog được xử lý; hai đội xác minh | IC giữ incident ở trạng thái monitoring |
| 10:40 | Đạt tiêu chí ổn định, ghi timeline và follow-up | IC resolve/close theo quy trình |

Trong ví dụ, ACK của Payments lúc 10:11 chỉ nhận workstream Gateway; nó không tự động chuyển quyền điều phối toàn bộ incident. Nếu muốn chuyển cả incident, hai đội phải xác nhận lại primary owner và IC.

## 12. Các lỗi handoff thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ forward alert rồi coi như xong | Không ai xác nhận trách nhiệm | Yêu cầu ACK rõ ràng và ghi owner mới |
| Đội ban đầu rời incident trước ACK | Tạo khoảng trống trách nhiệm | Giữ owner hiện tại tới khi bàn giao được chấp nhận |
| Chuyển mà không gửi bằng chứng | Đội nhận phải lặp lại điều tra, kéo dài thời gian xử lý | Gửi impact, timeline, metric, trace, hành động đã thử |
| Nhầm giả thuyết với root cause | Đội nhận đi sai hướng | Gắn nhãn rõ observed, confirmed và suspected |
| Không nói rõ phạm vi handoff | Nhiệm vụ bị bỏ sót hoặc hai đội cùng nghĩ đội kia xử lý | Ghi rõ chuyển workstream hay primary ownership |
| Chỉ trao đổi trong chat, không cập nhật incident | Ca trực sau không biết ai đang phụ trách | Ghi actor, thời điểm và quyết định trong incident record |
| Đội nhận không ACK nhưng không escalation | Page bị bỏ quên | Dùng deadline và escalation chain đã công bố |
| Nhiều đội tạo incident riêng | Mất bức tranh chung, trùng cập nhật | Dùng incident chung với owner theo workstream |
| Routing vẫn gửi về đội cũ | Page tiếp theo tiếp tục sai người | Cập nhật ownership metadata, route và lịch trực sau handoff |

## 13. Checklist chuyển trách nhiệm

Trước khi kết thúc handoff, xác nhận:

- [ ] Đã xác minh triệu chứng và mức ảnh hưởng tới người dùng.
- [ ] Đã xác định owner dựa trên nguồn ownership chính thức hoặc đã dùng fallback.
- [ ] Đội nhận được page qua kênh trực phù hợp với severity.
- [ ] Đã gửi incident ID, dashboard, runbook, timeline và bằng chứng liên quan.
- [ ] Dữ kiện, giả thuyết và phần chưa biết được tách biệt.
- [ ] Đội nhận đã ACK rõ ràng phạm vi trách nhiệm.
- [ ] Đã ghi người gửi, người nhận, thời điểm và phạm vi bàn giao.
- [ ] Đã xác định primary owner, incident commander và workstream owner.
- [ ] Đội ban đầu chỉ rời vai trò sau khi có xác nhận tiếp quản.
- [ ] Escalation vẫn hoạt động nếu đội nhận không phản hồi.
- [ ] Alert routing và service ownership được cập nhật nếu trách nhiệm dài hạn thay đổi.
- [ ] Có thời điểm cập nhật tiếp theo và người chịu trách nhiệm.

## 14. Đo chất lượng chuyển giao

Theo dõi các chỉ số để phát hiện điểm nghẽn trong phối hợp:

- **Time to correct owner:** thời gian từ lúc page đầu tới khi xác định đúng đội sở hữu.
- **Handoff acceptance time:** thời gian từ yêu cầu bàn giao tới ACK tiếp quản.
- **Unaccepted handoff rate:** tỷ lệ yêu cầu chuyển giao không được đội nhận xác nhận.
- **Bounce count:** số lần incident bị chuyển qua lại giữa các đội trước khi có owner rõ ràng.
- **Time to first useful action:** thời gian tới hành động đầu tiên của đội có chuyên môn phù hợp.
- **Context completeness:** tỷ lệ handoff có đủ impact, timeline, evidence, actions tried và next step.
- **Misroute rate:** tỷ lệ page gửi sai đội do metadata hoặc route lỗi thời.

Nếu handoff acceptance time cao, xem lại lịch trực, kênh liên hệ và deadline ACK. Nếu bounce count cao, cải thiện service catalog, dependency ownership và quy tắc phân định workstream. Nếu đội nhận thường phải hỏi lại cùng thông tin, cải thiện template và dữ liệu trong alert notification.

Chuyển trách nhiệm tốt là một giao dịch có xác nhận: đội gửi nêu rõ vấn đề và phạm vi cần chuyển; đội nhận xác nhận trách nhiệm; incident record lưu người phụ trách và bước tiếp theo. Khi giữ trách nhiệm trong thời gian chờ và escalation đúng hạn, sự cố không bị bỏ trống chỉ vì nó nằm giữa ranh giới của hai đội.
