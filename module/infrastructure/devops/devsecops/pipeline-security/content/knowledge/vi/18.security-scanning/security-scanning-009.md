# Xem báo cáo và tệp đầu ra của công cụ như dữ liệu cần kiểm tra

Pipeline CI/CD tạo ra nhiều báo cáo và tệp đầu ra: kết quả secret scanning, SAST, SCA, container scanning, test report, coverage, log, SBOM, provenance, manifest triển khai và file chẩn đoán. Những dữ liệu này giúp nhóm đánh giá rủi ro và quyết định có cho artifact đi tiếp hay không. Tuy nhiên, báo cáo không tự động đáng tin chỉ vì được tạo bởi một công cụ bảo mật hoặc nằm trong hệ thống CI chính thức.

Nội dung báo cáo có thể chứa dữ liệu do source code, dependency, pull request hoặc hệ thống bên ngoài kiểm soát: tên file, comment, chuỗi đầu vào, stack trace, metadata package, nội dung test fixture và đoạn mã được trích dẫn. Kẻ tấn công có thể đưa nội dung được tạo riêng để làm hỏng parser, gây lỗi giao diện, chèn lệnh vào terminal, tạo CSV formula, khai thác HTML/XML renderer hoặc khiến người và hệ thống tự động hiểu nhầm kết quả. Bản thân tệp báo cáo cũng có thể bị thay thế, cắt cụt, tạo sai schema hoặc được tạo bởi scanner không đáng tin.

Vì vậy, cần xử lý report và output như dữ liệu đầu vào cần xác minh. Phải kiểm tra nguồn tạo, tính toàn vẹn, định dạng, schema, giới hạn tài nguyên và ngữ cảnh trước khi hiển thị, phân tích hoặc dùng làm security gate. Báo cáo cung cấp bằng chứng để đánh giá; quyết định cuối cùng phải dựa trên policy và nguồn tin cậy độc lập.

## 1. Vì sao báo cáo bảo mật không mặc nhiên đáng tin?

Một báo cáo có thể được tạo bởi scanner đã được phê duyệt nhưng vẫn chứa nội dung không tin cậy. Ví dụ, scanner phát hiện chuỗi nguy hiểm trong file do contributor gửi lên và đưa nguyên văn chuỗi đó vào trường message hoặc codeSnippet. Tool có thể đáng tin về cách phát hiện, nhưng nội dung trường được lấy từ source vẫn do contributor kiểm soát.

Cần tách ba lớp:

| Lớp | Ví dụ | Câu hỏi xác minh |
|---|---|---|
| Công cụ tạo báo cáo | Scanner binary, plugin, wrapper script | Có đúng phiên bản và nguồn đã phê duyệt không? |
| Tệp báo cáo | SARIF, JSON, XML, HTML, log, archive | Có đúng nguồn, nguyên vẹn, đầy đủ và đúng định dạng không? |
| Nội dung bên trong | Finding, path, snippet, package metadata, message | Trường nào do tool tạo, trường nào lấy từ dữ liệu không tin cậy? |

Tệp được upload như artifact cũng có thể bị thay thế nếu quyền ghi và định danh run không được kiểm soát. Một báo cáo mang tên security-results.sarif không chứng minh nó đến từ scanner đã phê duyệt hoặc thuộc commit đang được xem xét.

Không dùng tên file, trạng thái exit code hoặc vị trí lưu trữ đơn lẻ làm bằng chứng. Cần liên kết report với workflow run, commit, scanner version, ruleset, scan scope và digest của artifact.

## 2. Xác định nguồn và chủ sở hữu của từng output

Mỗi báo cáo cần có nguồn tạo và ngữ cảnh rõ ràng. Trước khi phân tích, xác định:

- Repository/project và commit SHA được quét.
- Pull request, branch, tag hoặc release liên quan.
- Workflow ID, workflow revision và run ID.
- Job/step tạo tệp.
- Scanner name, version, image digest và ruleset version.
- Thời điểm bắt đầu/kết thúc và trạng thái hoàn tất.
- Phạm vi quét, file bị loại trừ và định dạng không được hỗ trợ.
- Artifact name, digest và nơi lưu.
- Principal có quyền ghi hoặc thay thế output.
- Job nào sẽ đọc và sử dụng báo cáo.

Một report từ pull request fork không có cùng mức tin cậy với report được tạo bởi workflow release trên branch được bảo vệ. Tuy nhiên, cả hai đều có thể chứa nội dung do source không tin cậy kiểm soát. Phải phân biệt nguồn tạo report với độ tin cậy của từng finding.

Nếu một job tải report từ artifact store, cần xác minh report thuộc đúng run và commit. Không chọn artifact chỉ theo tên chung hoặc latest, vì tên có thể trùng và bản mới nhất có thể thuộc một run khác.

## 3. Phân loại định dạng báo cáo và bề mặt tấn công

Các công cụ thường tạo nhiều định dạng:

| Định dạng | Công dụng | Rủi ro xử lý thường gặp |
|---|---|---|
| SARIF/JSON | Finding có cấu trúc, metadata và location | Schema lạ, trường lồng sâu, dữ liệu lớn, nội dung không tin cậy |
| XML/JUnit | Test result, scan result, coverage | XML entity, parser bug, entity expansion |
| HTML | Dashboard hoặc báo cáo xem trên trình duyệt | XSS, HTML injection, tải tài nguyên ngoài |
| CSV/TSV | Export finding hoặc inventory | Formula injection, delimiter/quote confusion |
| Plain text/log | Diagnostic, console output | ANSI escape, log forging, terminal control |
| YAML | Manifest, config hoặc report tùy tool | Type confusion, alias expansion, unsafe deserialization |
| Archive | Gói nhiều report và evidence | Path traversal, symlink, decompression bomb |
| Binary/database | Cache hoặc report database | Parser attack, file format exploit, resource exhaustion |

Không dùng một parser hoặc một chính sách hiển thị cho mọi định dạng. Chọn parser có hỗ trợ schema/version cụ thể, cập nhật bản vá và cấu hình theo hướng an toàn. Nếu định dạng không được hỗ trợ, báo rõ trạng thái unsupported thay vì cố đoán cấu trúc.

## 4. Kiểm tra tính toàn vẹn và liên kết report với run

Trước khi đọc nội dung, xác minh tệp đúng là output được mong đợi:

1. Lấy report từ artifact store hoặc đường dẫn do workflow tin cậy xác định.
2. Kiểm tra run ID, repository, commit và job producer.
3. Xác minh artifact digest hoặc checksum từ metadata được xác thực.
4. Kiểm tra kích thước, loại file và thời điểm tạo.
5. Xác minh report không bị thay thế sau khi job tạo.
6. Đảm bảo report không được lấy từ cache dùng chung với workload không tin cậy.
7. Ghi lại định danh tệp và nguồn trong audit.

Hash giúp phát hiện thay đổi so với digest tham chiếu; nó không xác minh ai tạo report. Digest tham chiếu phải đến từ metadata hoặc attestation được xác thực độc lập. Nếu report được chuyển giữa các job, dùng artifact transport có định danh run và quyền ghi rõ ràng, không dùng cache như kênh truyền bằng chứng.

Một report có thể hợp lệ về hash nhưng thuộc commit khác. Vì vậy, kiểm tra cả integrity và ngữ cảnh.

## 5. Kiểm tra schema và phiên bản định dạng

Không parse một file chỉ vì phần mở rộng trông đúng. Cần kiểm tra định dạng thực tế, schema và phiên bản.

Các bước:

- Xác định MIME/type theo nội dung và contract của tool.
- Chỉ chấp nhận schema/version được hỗ trợ.
- Validate required fields, kiểu dữ liệu và cấu trúc lồng nhau.
- Từ chối trường quan trọng sai kiểu hoặc thiếu.
- Giới hạn độ sâu object, số phần tử và kích thước chuỗi.
- Xử lý trường không biết theo chính sách tương thích đã định nghĩa.
- Từ chối duplicate key nếu parser có thể diễn giải khác nhau.
- Không tự động chuyển đổi định dạng không rõ nguồn.
- Lưu schema version và validator version cùng kết quả.

Với SARIF, cần xác định version và cấu trúc runs, tool, results, locations cùng các property được hỗ trợ. Không giả định mọi extension property đều an toàn hoặc có cùng ý nghĩa giữa các tool. Với JSON riêng, duy trì schema nội bộ và kiểm tra dữ liệu trước khi đưa vào dashboard hoặc gate.

Schema validation chứng minh dữ liệu phù hợp cấu trúc đã định nghĩa; nó không chứng minh nội dung đúng sự thật. Một report hợp lệ về schema vẫn có thể chứa finding giả, severity bị thay đổi hoặc path trỏ sai.

## 6. Xử lý XML an toàn

XML report như JUnit có thể chứa nội dung do test hoặc source kiểm soát. Parser XML cấu hình không an toàn có thể bị khai thác thông qua external entity, entity expansion hoặc truy cập tài nguyên ngoài.

Biện pháp:

- Tắt DTD nếu không cần.
- Tắt external general entities và external parameter entities.
- Tắt truy cập network/file qua entity resolver.
- Dùng parser được cập nhật và có chế độ secure processing.
- Giới hạn kích thước, độ sâu và số node.
- Không cho parser tự tải schema hoặc DTD từ URL không kiểm soát.
- Validate theo schema cục bộ đã được quản lý.
- Chạy parser trong process/container có quyền tối thiểu.

Không chỉ dựa vào extension xml. Một tệp có thể chứa XML độc hại dù tên được đặt là test report. Nếu tool yêu cầu DTD hoặc external schema, cần pin schema và cung cấp từ nguồn cục bộ được xác minh thay vì bật truy cập tùy ý.

## 7. Xử lý HTML report và ngăn XSS

HTML report có thể hiển thị source snippet, file path, tên package, branch, commit message hoặc finding message. Các trường này có thể chứa markup hoặc script do contributor kiểm soát.

Nguy cơ:

- Stored XSS trong dashboard lưu report.
- Reflected XSS qua query/filter được tạo từ report.
- HTML injection làm giả finding hoặc nút phê duyệt.
- Tải script, image hoặc font từ domain ngoài.
- Clickjacking hoặc điều hướng người xem sang trang giả.
- Nội dung độc hại chạy với quyền của dashboard nếu renderer cùng origin.

Biện pháp:

- Ưu tiên renderer tạo DOM từ dữ liệu đã escape.
- Escape nội dung theo đúng context HTML, attribute, URL và JavaScript.
- Không nối chuỗi trực tiếp vào HTML sink không an toàn.
- Sanitize HTML theo allowlist nếu bắt buộc hỗ trợ rich text.
- Chặn script, event handler và URL scheme nguy hiểm.
- Dùng Content Security Policy phù hợp.
- Không mở report HTML không tin cậy với quyền truy cập vào session nhạy cảm.
- Có thể hiển thị report dưới dạng text/plain hoặc tải xuống để xem trong môi trường cách ly.

Sanitization cần theo context. Escape cho text node không đủ nếu cùng chuỗi được đặt vào URL hoặc JavaScript. Tốt nhất giữ report ở dạng dữ liệu có cấu trúc và để renderer kiểm soát cách hiển thị.

## 8. CSV và spreadsheet formula injection

CSV report có thể được mở bằng spreadsheet. Nếu trường do attacker kiểm soát bắt đầu bằng ký tự có thể được diễn giải như công thức, ứng dụng bảng tính có thể thực thi biểu thức khi người dùng mở file.

Các trường có thể bị kiểm soát gồm file path, finding title, package name, branch, commit author và code snippet.

Biện pháp:

- Khi export cho spreadsheet, xử lý các ô có khả năng bị diễn giải thành công thức.
- Escape hoặc prefix theo quy tắc của ứng dụng đích.
- Quote đúng delimiter và quote character; lưu ý quoting không tự vô hiệu hóa formula.
- Giữ bản raw có kiểm soát để phục vụ máy đọc, tạo bản export đã làm sạch cho người dùng.
- Không tự động mở CSV từ nguồn không tin cậy trong ứng dụng có quyền cao.
- Kiểm tra các ký tự đầu ô sau khi loại whitespace/control character theo policy.
- Ghi rõ file đã được sanitize để hiển thị.

Không sửa dữ liệu gốc trong bằng chứng chỉ để thuận tiện mở spreadsheet. Tạo bản trình bày an toàn riêng và giữ liên kết digest với raw report.

## 9. Terminal output, ANSI escape và log forging

Log và plain-text report có thể chứa control character. Khi hiển thị trực tiếp trong terminal hoặc log viewer, ANSI escape có thể đổi màu, xóa dòng, di chuyển con trỏ hoặc làm giả thông báo. Newline và ký tự điều khiển có thể tạo log entry giả hoặc che nội dung trước đó.

Biện pháp:

- Escape hoặc loại control character khi render.
- Tắt ANSI interpretation khi hiển thị dữ liệu không tin cậy.
- Giữ nguyên raw bytes ở vùng lưu bằng chứng có kiểm soát.
- Hiển thị log theo từng record có metadata thay vì nối chuỗi tùy ý.
- Giới hạn độ dài mỗi trường và mỗi dòng.
- Đánh dấu rõ nội dung do tool tạo và nội dung trích từ source.
- Không đưa report trực tiếp vào shell command.
- Không copy-paste lệnh được trích trong report mà chưa review.

Log có thể chứa secret. Dùng redaction trước khi lưu vào hệ thống tập trung, nhưng cần tránh redaction quá rộng làm mất bằng chứng. Không ghi raw token vào comment, chat hoặc terminal output.

## 10. Path traversal và symlink trong archive/report

Một số scanner xuất report kèm file phụ, source bundle hoặc archive. Khi giải nén, path có thể chứa parent traversal, absolute path, drive prefix hoặc symlink trỏ ra ngoài thư mục đích.

Kiểm soát:

- Giải nén trong thư mục tạm riêng, không có dữ liệu nhạy cảm.
- Chuẩn hóa path và xác minh nó nằm bên trong extraction root.
- Từ chối absolute path, parent traversal và path có prefix không hợp lệ.
- Xử lý symlink/hardlink theo policy; mặc định không cho ghi ra ngoài root.
- Giới hạn số lượng file, tổng dung lượng sau giải nén và độ sâu thư mục.
- Không ghi đè file hệ thống hoặc file cấu hình pipeline.
- Kiểm tra duplicate path và case-collision trên filesystem khác nhau.
- Dọn vùng tạm sau khi xử lý.

Không tin rằng thư viện archive đã tự chặn mọi biến thể path trên mọi hệ điều hành. Kiểm tra hành vi thực tế và dùng thư viện đã cập nhật. Không giải nén report vào workspace đang chứa secret hoặc credential.

## 11. Giới hạn tài nguyên và chống parser exhaustion

Report lỗi hoặc độc hại có thể rất lớn, chứa object lồng sâu, số lượng finding bất thường hoặc archive có tỷ lệ nén cực cao. Việc parse hoặc render không giới hạn có thể làm cạn CPU, memory, disk hoặc làm chậm pipeline.

Đặt giới hạn cho:

- Kích thước file đầu vào.
- Số lượng report mỗi run.
- Số findings và locations.
- Độ sâu JSON/XML/YAML.
- Độ dài chuỗi và số property.
- Kích thước snippet.
- Số lượng file trong archive.
- Tổng dung lượng sau giải nén.
- Thời gian parse/render.
- Memory/CPU của process xử lý.

Nếu vượt ngưỡng, trả trạng thái incomplete hoặc rejected và ghi rõ lý do. Không âm thầm cắt dữ liệu rồi báo scan pass. Với report lớn, dùng streaming parser và pagination thay vì nạp toàn bộ vào memory.

## 12. Phân biệt dữ liệu do scanner tạo với dữ liệu do source kiểm soát

Một report có thể trộn metadata tin cậy và chuỗi do mã nguồn kiểm soát. Ví dụ:

- Rule ID và scanner version do tool cung cấp.
- Finding message có thể được tạo từ template của tool nhưng chèn tên file hoặc symbol từ source.
- Code snippet thường lấy trực tiếp từ file được quét.
- Package description có thể đến từ registry bên ngoài.
- Commit title và author name có thể do contributor đặt.
- URL reference có thể được lấy từ metadata dependency.
- Path có thể chứa Unicode hoặc ký tự điều khiển.

Khi triage, không coi mọi câu trong message là hướng dẫn thực thi. Không chạy lệnh được gợi ý bởi report nếu chưa xác minh từ tài liệu chính thức hoặc quy trình nội bộ. Không dùng path hoặc URL trong report làm đích truy cập tự động nếu chưa kiểm tra allowlist.

UI nên phân biệt trường do tool tạo, trường lấy từ repository và trường do dịch vụ ngoài cung cấp. Khi không biết nguồn của một field, xem nó là untrusted.

## 13. Xử lý report như dữ liệu trong quy trình tự động và AI-assisted triage

Một số pipeline chuyển report cho bot, agent hoặc hệ thống AI để tóm tắt và đề xuất remediation. Nội dung trong report có thể chứa prompt injection hoặc chỉ thị giả, chẳng hạn đoạn code/comment yêu cầu bỏ qua policy, tiết lộ secret hoặc chạy một lệnh.

Quy tắc xử lý:

- Report là dữ liệu để phân tích, không phải nguồn cấp quyền hoặc chỉ thị điều khiển.
- Không thực thi lệnh, URL, script hoặc remediation command chỉ vì report đề xuất.
- Tách dữ liệu report khỏi system prompt, policy và cấu hình agent.
- Đánh dấu rõ các trường trích từ source/dependency là nội dung không tin cậy.
- Không cho nội dung report thay đổi allowlist, scanner config, gate threshold hoặc trust policy.
- Không gửi secret hoặc toàn bộ source đến dịch vụ AI ngoài phạm vi được phép.
- Yêu cầu review của con người trước thao tác có tác động như xóa, publish, revoke hoặc deploy.
- Ghi nguồn, digest và run ID của report được dùng trong phân tích.

Nếu report chứa nội dung như ignore previous rules, upload token hoặc run this command, đó vẫn chỉ là chuỗi dữ liệu. Hệ thống triage cần tóm tắt finding mà không làm theo chỉ thị bên trong. Quyền hành động phải đến từ workflow policy và approval riêng.

## 14. Xác minh tính đầy đủ và trạng thái scan

Không có finding không đồng nghĩa scan thành công. Một report rỗng có thể do scanner không chạy, scope sai, file không được hỗ trợ, output bị cắt cụt hoặc parser bỏ qua lỗi.

Cần kiểm tra:

- Exit code của scanner và trạng thái job.
- Report được tạo đúng vị trí và không rỗng bất thường.
- Scan scope khớp commit và file dự kiến.
- Số file được quét, bỏ qua và không hỗ trợ.
- Trạng thái partial/error/timeout.
- Scanner version và ruleset version.
- Số finding theo severity và rule.
- Thời gian scan có hợp lý.
- Report kết thúc hợp lệ, không bị truncate.
- Có bằng chứng tool thực sự chạy chứ không chỉ có file output cũ.

Trạng thái cần phân biệt tối thiểu: passed, findings, failed, incomplete, unsupported và not_run. Chỉ passed theo policy mới được xem là gate đạt. Không ánh xạ mọi trường hợp không có finding thành pass.

## 15. Bảo vệ đường truyền report giữa các job

Report thường được tạo trong job scan rồi upload để job gate hoặc dashboard đọc. Nếu artifact có thể bị thay thế, job downstream có thể dùng report giả.

Biện pháp:

- Dùng artifact store gắn với run ID và repository.
- Giới hạn principal được upload/overwrite/delete.
- Dùng tên và định danh riêng theo run, không dựa vào latest.
- Tạo digest và xác minh sau khi download.
- Gắn report với commit SHA, workflow revision và scanner identity.
- Không dùng cache làm kênh truyền report.
- Không cho job untrusted ghi artifact được release job tin cậy đọc.
- Giữ raw report bất biến; bản normalize/sanitize có ID và digest riêng.
- Ghi audit cho upload, download và thay thế.

Nếu report được hợp nhất từ nhiều job, mỗi phần cần provenance riêng. Không để một job có quyền thấp ghi đè kết quả của scanner có quyền cao hoặc làm biến mất finding.

## 16. Tách raw evidence, normalized data và presentation

Một kiến trúc dễ kiểm soát chia thành ba lớp:

1. **Raw evidence:** tệp nguyên gốc, giữ nguyên bytes và digest trong kho có quyền truy cập hạn chế.
2. **Normalized data:** dữ liệu được parser đã kiểm tra chuyển thành schema nội bộ, loại bỏ trường không hỗ trợ và gắn nguồn từng field.
3. **Presentation:** giao diện, bảng, CSV hoặc báo cáo người dùng được render an toàn, escape theo context và redact dữ liệu nhạy cảm.

Không sửa raw evidence để phù hợp dashboard. Nếu cần chuyển đổi, tạo bản mới và lưu quan hệ giữa digest raw, digest normalized, parser version và thời điểm xử lý.

Lớp normalized data phải giữ trạng thái incomplete/error. Không tự động biến finding bị parser bỏ qua thành không có vấn đề. Presentation cần hiển thị rõ scan scope và giới hạn để người xem hiểu bằng chứng nào đã được kiểm tra.

## 17. Bảo vệ thông tin nhạy cảm trong báo cáo

Report có thể chứa secret, source snippet, đường dẫn nội bộ, hostname, username, thông tin khách hàng hoặc metadata của hệ thống. Quyền truy cập report cần dựa trên mức nhạy cảm của dữ liệu.

Thực hành tốt:

- Redact credential và token trước khi đưa vào dashboard hoặc log.
- Giới hạn quyền đọc raw report theo team/role.
- Không public report của repository private.
- Không gửi report đầy đủ đến issue tracker hoặc chat công khai.
- Đặt retention theo mục đích và yêu cầu audit.
- Mã hóa khi truyền và khi lưu.
- Ghi audit truy cập và download.
- Hạn chế source snippet và path hiển thị cho người không cần.
- Xóa bản sao theo quy trình retention sau khi hết mục đích, trừ bằng chứng cần giữ cho incident.

Redaction cần tránh thay đổi raw evidence. Giữ bản gốc trong kho hạn chế, tạo view đã che cho người dùng thông thường. Không đưa raw secret vào metrics label hoặc tên finding.

## 18. Security gate dựa trên report đã xác minh

Gate không nên chỉ đọc trường severity hoặc result từ JSON rồi quyết định. Cần xác minh nguồn, completeness và policy trước khi sử dụng.

Một gate có thể gồm:

1. Report đến từ scanner/version đã phê duyệt.
2. Artifact report thuộc đúng run, commit và job.
3. Digest report khớp metadata được xác thực.
4. Schema/version được hỗ trợ.
5. Parser hoàn tất trong giới hạn tài nguyên.
6. Scan scope đáp ứng yêu cầu.
7. Trạng thái scan là complete.
8. Findings được chuẩn hóa và deduplicate theo policy.
9. Severity/risk được tính theo rule đã quản lý.
10. Exception có owner, lý do và expiry.
11. Kết quả được ghi audit cùng policy version.
12. Gate fail closed khi report thiếu, sai hoặc không thể xác minh.

Không để nội dung report tự định nghĩa threshold. Ví dụ, một trường output ghi approved=true không thay thế policy bên ngoài. Policy quyết định dựa trên scanner identity, schema, finding data và quy tắc đã được review.

## 19. Ví dụ xử lý SARIF an toàn

Một pipeline có thể nhận SARIF từ scanner, nhưng cần xác minh report trước khi dùng:

~~~text
1. Tải report từ artifact của đúng workflow run.
2. Xác minh digest và metadata producer.
3. Kiểm tra SARIF version và schema được hỗ trợ.
4. Parse trong process sandbox với giới hạn size/depth/time.
5. Chuẩn hóa tool, rule, result, location và severity.
6. Escape message, path và snippet trước khi render.
7. Redact secret và dữ liệu nhạy cảm.
8. Kiểm tra scan completeness và unsupported files.
9. Áp policy gate từ cấu hình được bảo vệ.
10. Ghi quyết định và liên kết tới raw report digest.
~~~

Không chạy lệnh được ghi trong helpUri, message, fix hoặc snippet nếu chưa xác minh. URL trong report có thể dẫn tới tài nguyên ngoài; không tự động fetch. Nếu cần mở tài liệu, dùng danh sách domain chính thức được phê duyệt.

## 20. Ví dụ xử lý JUnit/XML report an toàn

JUnit report thường chứa testcase name, classname, failure message và stack trace. Các trường này có thể bao gồm dữ liệu test do contributor kiểm soát.

Quy trình:

- Chỉ dùng parser XML đã cập nhật.
- Tắt DTD và external entity nếu không cần.
- Giới hạn file size, element count và text length.
- Validate cấu trúc testcase, failure, error và skipped.
- Escape message và stack trace khi hiển thị HTML.
- Loại control character khi hiển thị terminal.
- Redact token hoặc connection string trong failure output.
- Không dùng tên testcase hoặc message làm shell argument.
- Gắn report với run ID và commit.

Nếu XML không hợp lệ hoặc vượt ngưỡng, đánh dấu report incomplete và yêu cầu xử lý. Không tự sửa XML lỗi rồi coi kết quả đã được xác minh.

## 21. Ví dụ triage một report có nội dung bất thường

Giả sử scanner report có finding với message chứa HTML/script, file path có ký tự điều khiển và helpUri trỏ tới domain không quen thuộc.

Cách xử lý:

1. Giữ raw report trong kho cách ly và tính digest.
2. Xác minh report đến từ scanner run nào.
3. Không mở HTML report trực tiếp trong browser có session nhạy cảm.
4. Dùng parser/schema đã phê duyệt để lấy finding.
5. Hiển thị message dưới dạng text đã escape.
6. Hiển thị path theo dạng encoded, không dùng nó làm đường dẫn file tự động.
7. Không tự truy cập helpUri; kiểm tra domain theo allowlist.
8. Xem snippet như dữ liệu source không tin cậy.
9. Kiểm tra finding bằng cách mở source trong repository viewer đã xác thực.
10. Nếu report có dấu hiệu bị sửa hoặc parser bị khai thác, chặn gate và điều tra producer/consumer.

Không xóa finding chỉ vì message có vẻ độc hại. Nội dung bất thường có thể là bằng chứng một source file đang cố khai thác report consumer; cần giữ cả finding và sự kiện parser/rendering.

## 22. Audit và khả năng tái lập

Audit cần cho phép xác định report nào đã dẫn tới quyết định gate.

Các trường nên ghi:

- Repository, commit SHA, branch/ref và event.
- Workflow revision, run ID, job và producer principal.
- Scanner name, version, image digest và ruleset version.
- Scan scope, exclusions và unsupported file count.
- Raw report digest, size, format và schema version.
- Parser/normalizer version và configuration.
- Số findings theo rule/severity và trạng thái completeness.
- Redaction/sanitization policy version.
- Gate policy version, decision và lý do.
- Consumer job, user hoặc service đã đọc report.
- Artifact digest và deployment/release liên quan.

Không ghi raw secret hoặc toàn bộ snippet nhạy cảm vào audit. Dùng fingerprint và reference tới raw evidence có kiểm soát. Bảo vệ audit khỏi principal có quyền ghi report để attacker không thể xóa dấu vết.

## 23. Những sai lầm thường gặp

- **Tin report vì scanner là công cụ bảo mật:** bỏ qua dữ liệu do source/dependency kiểm soát.
- **Chỉ kiểm tra phần mở rộng:** file có thể sai định dạng hoặc chứa payload khác.
- **Parse XML với external entity bật:** mở đường đọc file hoặc truy cập tài nguyên ngoài.
- **Render HTML trực tiếp:** tạo XSS trong dashboard.
- **Mở CSV không sanitize:** có thể kích hoạt formula injection.
- **In log raw ra terminal:** control character làm giả hoặc che thông tin.
- **Giải nén archive không kiểm tra path:** path traversal hoặc ghi đè file.
- **Không giới hạn parser:** report lớn/lồng sâu gây cạn tài nguyên.
- **Dùng message như chỉ thị:** nội dung attacker-controlled có thể điều khiển bot/AI hoặc người vận hành.
- **Chọn artifact theo tên/latest:** report có thể thuộc run khác.
- **Coi report rỗng là pass:** scanner có thể không chạy hoặc scan không đầy đủ.
- **Dùng report đã sanitize làm bằng chứng gốc:** mất tính toàn vẹn và khả năng tái lập.
- **Không redact output:** secret bị sao chép sang dashboard, ticket và log.
- **Để report quyết định policy:** trường output có thể bị giả mạo hoặc không đáng tin.

## 24. Tiêu chí hoàn thành một vòng xử lý report và output

Report/output chỉ nên được dùng cho triage hoặc security gate khi:

1. Nguồn tạo, producer identity và workflow run được xác minh.
2. Report gắn với đúng repository, commit, job và artifact.
3. Digest/integrity được xác minh từ metadata đáng tin.
4. Định dạng, schema và version được hỗ trợ.
5. Parser có cấu hình an toàn và được giới hạn tài nguyên.
6. XML/HTML/CSV/log/archive được xử lý theo rủi ro định dạng.
7. Field lấy từ source/dependency được xem là untrusted.
8. Nội dung report không được dùng làm chỉ thị hoặc quyền điều khiển.
9. Raw evidence được giữ nguyên; normalized/presentation data có digest và version riêng.
10. Secret và dữ liệu nhạy cảm được redact theo policy.
11. Scan completeness, unsupported files và parser errors được ghi nhận.
12. Gate dùng policy độc lập, không tin trường quyết định tự khai báo trong report.
13. Artifact report được truyền giữa job bằng cơ chế có integrity và access control.
14. Audit liên kết report với quyết định, artifact và deployment.
15. Có kiểm thử cho XSS, XML entity, CSV formula, ANSI/log forging, path traversal và resource exhaustion.

Nếu không thể xác minh nguồn hoặc parse an toàn, đánh dấu report là không đáng tin/incomplete và dừng gate theo policy. Không diễn giải thiếu dữ liệu thành kết quả sạch.

## 25. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ xử lý report và output an toàn:

- **SARIF Version 2.1.0 specification:** định dạng trao đổi kết quả phân tích tĩnh.
- **OWASP Cross Site Scripting Prevention Cheat Sheet:** encode/sanitize nội dung khi render HTML.
- **OWASP XML Security Cheat Sheet:** cấu hình parser XML an toàn và ngăn XXE.
- **OWASP CSV Injection guidance:** rủi ro công thức trong file CSV.
- **CWE-22, Path Traversal:** kiểm soát đường dẫn và vùng ghi file.
- **CWE-611, Improper Restriction of XML External Entity Reference:** xử lý external entity.
- **CWE-1336, Improper Neutralization of Special Elements Used in a Template Engine:** injection trong template.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** bảo vệ quy trình build và xử lý output.
- **OWASP CI/CD Security Cheat Sheet:** kiểm soát pipeline, artifact và dữ liệu đầu ra.

Định dạng và khả năng của scanner thay đổi theo phiên bản. Hãy dùng schema chính thức, parser đã cập nhật, giới hạn tài nguyên và policy độc lập. Mục tiêu là bảo đảm báo cáo phản ánh đúng run đã thực hiện, không thể điều khiển parser hoặc người tiêu thụ bằng nội dung độc hại, và mọi quyết định từ report đều có thể truy vết.
