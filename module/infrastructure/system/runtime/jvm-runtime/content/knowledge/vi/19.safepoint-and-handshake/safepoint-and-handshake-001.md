# Safepoint là gì và vì sao JVM cần phối hợp trạng thái luồng

## 1. Vì sao JVM cần một safepoint?

Một ứng dụng Java thường có nhiều luồng cùng đọc và thay đổi object, gọi phương thức, giữ reference trong register hoặc stack frame, đồng thời thực hiện I/O và đồng bộ hóa. Trong khi ứng dụng đang chạy, JVM đôi lúc cần thực hiện một thao tác đòi hỏi trạng thái của các luồng Java phải nhất quán tại cùng một thời điểm.

Ví dụ, một số pha của garbage collection cần biết chính xác object nào đang được tham chiếu. JVM phải nhận diện các reference đang nằm trong stack frame, register và vùng nhớ liên quan. Nếu một luồng vẫn thay đổi reference trong lúc collector đang quét trạng thái, kết quả có thể không nhất quán.

**Safepoint** là trạng thái phối hợp của JVM tại đó các luồng Java liên quan đã dừng ở những vị trí an toàn để JVM thực hiện một số thao tác toàn cục. Khi tất cả luồng cần tham gia đã đạt trạng thái phù hợp, JVM có thể chạy VM operation cần tính nhất quán đó.

Safepoint thường được nhắc đến cùng khái niệm *stop-the-world* (STW): trong khoảng thời gian thao tác yêu cầu, các luồng ứng dụng không tiếp tục thực thi Java code bình thường. Tuy nhiên, safepoint không có nghĩa mọi hoạt động của tiến trình hoặc mọi luồng native đều bị đóng băng tuyệt đối; phạm vi dừng phụ thuộc loại thao tác và trạng thái từng luồng.

## 2. Safepoint không phải là một lệnh Java

Safepoint là cơ chế nội bộ của JVM, không phải API mà ứng dụng gọi trực tiếp. JVM phối hợp các luồng để chúng dừng ở vị trí mà runtime có thể hiểu và kiểm tra trạng thái của chúng.

Một safepoint có thể được yêu cầu bởi VM operation như:

- Một pha stop-the-world của garbage collector.
- Một số thao tác cần xem xét hoặc thay đổi trạng thái toàn cục của runtime.
- Một số thao tác liên quan đến class redefinition, deoptimization hoặc kiểm tra trạng thái heap/thread, tùy JVM và phiên bản.

Không phải mọi hoạt động GC đều dừng toàn bộ ứng dụng. Các collector hiện đại có thể thực hiện nhiều pha concurrent trong khi Java thread tiếp tục chạy; chỉ những pha cần trạng thái toàn cục nhất quán mới yêu cầu safepoint hoặc cơ chế đồng bộ phù hợp.

Tương tự, không phải mọi lời gọi `System.gc()`, mọi lần tạo object hay mọi lần nạp lớp đều tự động tạo một safepoint ngay tại dòng code đó. Runtime quyết định thao tác nào cần phối hợp toàn cục.

## 3. JVM phối hợp các luồng để đạt safepoint như thế nào?

Trong HotSpot, safepoint thường được triển khai theo cơ chế phối hợp có sự tham gia của các Java thread. Khi VM thread yêu cầu một VM operation cần safepoint, JVM yêu cầu các luồng đang chạy Java tiến đến safepoint-safe state.

Ở mức khái quát:

1. VM thread bắt đầu yêu cầu một VM operation cần safepoint.
2. JVM công bố yêu cầu safepoint qua cơ chế polling/flag mà các luồng có thể quan sát.
3. Mỗi Java thread đi đến safepoint poll hoặc chuyển sang một trạng thái mà JVM đã biết là an toàn.
4. Luồng đến safepoint sẽ dừng phần thực thi Java bình thường và chờ yêu cầu được gỡ.
5. Khi các luồng cần tham gia đều ở trạng thái an toàn, VM operation được thực hiện.
6. JVM kết thúc safepoint, gỡ yêu cầu và cho phép các luồng tiếp tục.

Đây là mô tả logic. Cơ chế thực tế gồm nhiều chi tiết về compiler, interpreter, thread state, polling page và đồng bộ hóa nội bộ của HotSpot.

```mermaid
sequenceDiagram
    participant VM as VM thread
    participant T1 as Java thread A
    participant T2 as Java thread B
    participant T3 as Java thread C
    VM->>T1: Request safepoint
    VM->>T2: Request safepoint
    VM->>T3: Request safepoint
    T1->>VM: Reach safe state / park
    T2->>VM: Reach safe state / park
    Note over T3: Continues until next poll or safe transition
    T3->>VM: Reach safe state / park
    VM->>VM: Execute global VM operation
    VM-->>T1: Release
    VM-->>T2: Release
    VM-->>T3: Release
```

Thời gian từ lúc yêu cầu đến khi mọi luồng cần thiết đã sẵn sàng thường được gọi là *safepoint synchronization time* hoặc *time to reach safepoint*. Đây là phần quan trọng khi điều tra độ trễ safepoint.

## 4. Safepoint poll: luồng biết có yêu cầu dừng bằng cách nào?

JVM cần các điểm kiểm tra để luồng đang chạy có thể nhận ra yêu cầu safepoint. Các điểm này thường được gọi là **safepoint polls**.

Trong HotSpot, poll có thể được đặt ở những vị trí như:

- Điểm quay lại của vòng lặp (loop back-edge).
- Một số điểm vào/ra phương thức hoặc vị trí compiler/runtime quy định.
- Các điểm chuyển tiếp giữa Java code và runtime.
- Các vị trí mà interpreter hoặc mã máy JIT có thể kiểm tra trạng thái safepoint.

Với mã máy đã JIT biên dịch, HotSpot có thể dùng polling page hoặc cơ chế polling tương đương. Khi không có yêu cầu safepoint, phép kiểm tra thường có chi phí thấp. Khi có yêu cầu, luồng nhận biết và đi vào đường xử lý dừng.

Không phải mọi bytecode đều có một poll riêng. Compiler lựa chọn vị trí poll sao cho JVM có thể thu thập trạng thái luồng hợp lệ mà không làm chi phí kiểm tra tăng quá nhiều.

### 4.1. Vì sao vòng lặp dài vẫn thường có thể đạt safepoint?

Một vòng lặp Java chạy lâu không nhất thiết ngăn JVM đạt safepoint. HotSpot thường chèn poll tại back-edge để luồng có cơ hội nhận yêu cầu khi lặp.

Tuy vậy, một đoạn code có thể kéo dài thời gian đạt safepoint nếu nó ở trong vùng không có poll phù hợp, thực thi native code lâu, hoặc đang ở một trạng thái mà runtime phải chờ điều kiện đặc biệt. Khi điều tra, cần phân biệt vòng lặp Java thông thường với native call, critical section hoặc vùng runtime đặc biệt.

## 5. Luồng đang block hoặc ở native state được xử lý ra sao?

Không phải mọi Java thread đều đang chạy bytecode khi safepoint được yêu cầu. Một số luồng có thể đang:

- Chờ monitor hoặc condition.
- Park hoặc sleep.
- Chờ I/O.
- Thực thi native code qua JNI hoặc thư viện runtime.
- Chuyển tiếp giữa Java và native state.

JVM hiểu trạng thái của luồng và xác định liệu luồng đó đã an toàn cho VM operation hay cần tham gia thêm vào quá trình đồng bộ. Một luồng đã block ở trạng thái mà nó không thể thay đổi các reference Java liên quan có thể được xem là an toàn. Nếu luồng đang ở native state, khi quay lại Java execution, nó phải tuân theo quy tắc chuyển trạng thái và kiểm tra yêu cầu pending trước khi tiếp tục truy cập trạng thái Java theo cách không an toàn.

Các vùng JNI critical như khi giữ con trỏ từ `GetPrimitiveArrayCritical` có quy tắc đặc biệt. Chúng có thể hạn chế khả năng GC di chuyển dữ liệu hoặc làm chậm một số thao tác runtime. Vì vậy, native code cần tuân thủ hợp đồng JNI và không giữ critical region lâu hơn cần thiết.

Điểm cốt lõi là JVM không cần buộc mọi luồng đang ngủ phải thức dậy rồi chạy đến một dòng Java cụ thể. Runtime sử dụng trạng thái luồng và các giao thức chuyển tiếp để xác định khi nào có thể xem luồng là an toàn.

## 6. Safepoint và VM operation

**VM operation** là một thao tác nội bộ do JVM thực hiện, thường được điều phối bởi VM thread. Một số VM operation cần safepoint toàn cục; một số thao tác khác có thể chạy mà không cần dừng toàn bộ Java thread.

Ví dụ khái quát:

| Công việc | Có thể cần safepoint? | Lý do |
|---|---|---|
| Pha STW của garbage collector | Có | Cần trạng thái object/reference nhất quán trong pha dừng |
| Một số thao tác deoptimization toàn cục | Có thể | Cần phối hợp frame và trạng thái compiled code liên quan |
| Một số thao tác class redefinition hoặc thay đổi runtime metadata | Có thể | Cần đồng bộ trạng thái lớp và luồng theo implementation |
| Pha concurrent của collector | Không nhất thiết | Collector có thể làm việc song song với Java thread theo giao thức riêng |
| Một thao tác chỉ nhắm đến một Java thread | Có thể dùng handshake | Không nhất thiết phải dừng tất cả luồng |

Không nên gán nhãn safepoint cho mọi VM operation. Cách triển khai thay đổi theo HotSpot version, collector và loại thao tác.

## 7. Safepoint có hai phần thời gian cần phân biệt

Khi đọc log, cần phân biệt thời gian đưa các luồng đến trạng thái an toàn và thời gian thực hiện công việc sau khi đã đạt safepoint.

- **Time to reach safepoint / synchronization time:** thời gian JVM chờ các luồng đi đến trạng thái an toàn.
- **Time at safepoint:** thời gian VM operation thực sự chạy trong khi các luồng ứng dụng đã dừng theo yêu cầu.
- **Total time:** tổng thời gian của quá trình, thường gồm phần synchronization và phần operation.

Ví dụ minh họa:

| Thành phần | Thời gian giả định | Ý nghĩa |
|---|---:|---|
| Reaching safepoint | 180 ms | Một hoặc nhiều luồng mất thời gian mới đến được poll/safe state |
| At safepoint | 25 ms | VM operation chạy sau khi đạt trạng thái cần thiết |
| Total | 205 ms | Tổng thời gian quan sát cho sự kiện |

Đây là số liệu giả định để minh họa. Nếu chỉ nhìn tổng thời gian 205 ms, ta có thể kết luận nhầm rằng GC hoặc VM operation mất 205 ms. Trong ví dụ, phần lớn độ trễ đến từ việc chờ luồng đạt safepoint.

Ngược lại, nếu reaching time rất ngắn nhưng at-safepoint time dài, cần điều tra chính VM operation: ví dụ pha STW của GC, heap processing hoặc thao tác runtime cụ thể.

## 8. Handshake là gì và khác safepoint ở đâu?

**Thread-local handshake** là cơ chế cho phép JVM yêu cầu một thao tác được thực hiện trên một Java thread mục tiêu mà không cần đưa toàn bộ Java thread trong tiến trình vào một safepoint toàn cục.

Handshake thường được dùng khi công việc chỉ cần trạng thái nhất quán của một luồng hoặc một nhóm luồng cụ thể. Luồng mục tiêu nhận yêu cầu tại một điểm an toàn của chính nó, thực hiện callback/runtime action rồi tiếp tục. Các luồng không liên quan có thể tiếp tục chạy.

JEP 312 giới thiệu thread-local handshakes trong JDK 10. Cơ chế này giúp JVM thực hiện một số thao tác trước đây có thể cần safepoint toàn cục bằng cách chỉ phối hợp luồng liên quan.

| Tiêu chí | Safepoint toàn cục | Thread-local handshake |
|---|---|---|
| Phạm vi | Các Java thread cần tham gia trên toàn JVM | Một thread mục tiêu hoặc nhóm thread được chọn |
| Mục đích | Tạo trạng thái nhất quán toàn cục | Thực hiện thao tác cần trạng thái nhất quán của thread mục tiêu |
| Luồng không liên quan | Thường phải dừng trong khoảng safepoint | Có thể tiếp tục chạy |
| Cách phối hợp | Nhiều thread cùng đạt safe state | Thread mục tiêu xử lý yêu cầu handshake của nó |
| Ví dụ | Pha STW GC | Một số thao tác kiểm tra stack hoặc cập nhật trạng thái gắn với thread, tùy JVM |

Handshake không phải `synchronized`, không phải `Thread.suspend()` và không phải một API ứng dụng để tự dừng luồng. Đây là cơ chế runtime nội bộ.

### 8.1. Vì sao handshake giúp giảm độ trễ?

Giả sử JVM cần đọc trạng thái stack của một thread. Nếu dùng safepoint toàn cục, tất cả luồng ứng dụng có thể phải dừng dù thao tác chỉ quan tâm một thread. Với handshake, JVM có thể yêu cầu đúng thread đó đi đến điểm an toàn và thực hiện thao tác trên nó.

Điều này giảm phạm vi phối hợp và tránh dừng các luồng không liên quan. Tuy nhiên, handshake vẫn có thể phải chờ thread mục tiêu đến điểm xử lý yêu cầu. Nó không bảo đảm mọi thao tác hoàn tất tức thì.

### 8.2. Handshake không thay thế safepoint

Nếu thao tác cần trạng thái nhất quán của nhiều cấu trúc toàn cục hoặc cần bảo đảm không Java thread nào đang thay đổi heap theo cách gây mất an toàn, handshake riêng lẻ không đủ. JVM vẫn cần safepoint toàn cục hoặc một giao thức đồng bộ khác đáp ứng yêu cầu.

Có thể hình dung:

- Safepoint: dừng các luồng cần thiết để thực hiện một thao tác toàn cục.
- Handshake: phối hợp riêng với luồng mục tiêu để thực hiện một thao tác cục bộ.

Hai cơ chế bổ sung cho nhau; lựa chọn phụ thuộc phạm vi trạng thái mà VM operation cần quan sát hoặc thay đổi.

## 9. Điều gì làm thời gian đạt safepoint kéo dài?

Các nguyên nhân thường cần điều tra:

- Một thread đang chạy trong native method lâu và chưa quay về điểm chuyển trạng thái phù hợp.
- JNI critical region hoặc native library giữ tài nguyên theo cách hạn chế hoạt động GC/runtime.
- Một thread ở vùng code có poll thưa hoặc bị chậm ở điểm chuyển tiếp runtime.
- Một thread đang thực hiện công việc dài trước khi đến safepoint poll tiếp theo.
- Tải CPU cao khiến thread khó được scheduler của hệ điều hành cấp thời gian để chạy đến poll.
- Một số hoạt động runtime hoặc lock contention làm quá trình phối hợp kéo dài.

Không nên kết luận mọi safepoint chậm đều do “vòng lặp vô hạn”. Một vòng lặp Java bình thường thường có back-edge poll. Cần tìm thread cụ thể và trạng thái của nó trong log hoặc thread dump.

## 10. Tác động của safepoint đến ứng dụng

Khi ứng dụng thread bị dừng tại safepoint, latency của request đang chạy có thể tăng. Những request đang chờ ở tầng network hoặc database có thể không bị ảnh hưởng trực tiếp nếu chúng chưa cần chạy Java code, nhưng khi cần tiếp tục, chúng có thể phải chờ VM operation hoàn tất.

Các tác động thường thấy:

- Pha STW làm tăng pause time và có thể đẩy p99/p999 latency lên cao.
- Safepoint synchronization chậm có thể tạo độ trễ ngay cả khi VM operation bên trong ngắn.
- Nhiều safepoint ngắn nhưng xuất hiện dày có thể làm giảm throughput.
- Một safepoint dài có thể làm timeout ở client hoặc gây hiệu ứng dồn request khi ứng dụng tiếp tục.

Safepoint không phải lúc nào cũng là vấn đề. Một số thao tác toàn cục là cần thiết để giữ tính đúng đắn của runtime. Mục tiêu điều tra là xác định tần suất, thời lượng, nguyên nhân và tác động đến SLO.

## 11. Quan sát safepoint bằng unified logging

Trên JDK 9 trở lên, unified logging cung cấp log safepoint. Có thể bật khi khởi động:

```bash
java -Xlog:safepoint*=debug -jar app.jar
```

Để ghi cả GC và safepoint ra file:

```bash
java -Xlog:gc*,safepoint*=info:file=gc-safepoint.log:time,uptime,level,tags -jar app.jar
```

Khi đọc log, tìm:

- Tên VM operation hoặc lý do safepoint.
- Thời gian yêu cầu đến khi đạt safepoint.
- Thời gian operation chạy tại safepoint.
- Tổng thời gian và timestamp/uptime.
- Sự kiện có lặp lại theo chu kỳ hay trùng thời điểm với latency spike.

Tên tag, cấp log và định dạng chi tiết có thể thay đổi theo JDK/vendor. Nếu cần log sâu hơn, kiểm tra `java -Xlog:help` của đúng runtime.

### 11.1. JDK 8 và các cờ log cũ

JDK 8 chưa có unified logging. Một số bản HotSpot cung cấp các cờ chẩn đoán như:

```bash
java -XX:+PrintGCApplicationStoppedTime \
     -XX:+PrintSafepointStatistics \
     -XX:PrintSafepointStatisticsCount=1 \
     -jar app.jar
```

Các cờ và định dạng phụ thuộc bản phân phối JDK 8. Hãy kiểm tra bằng `java -XX:+PrintFlagsFinal -version` hoặc tài liệu của vendor trước khi sử dụng trong production.

## 12. Kết hợp safepoint log với GC log và thread dump

Safepoint log trả lời câu hỏi *khi nào* và *mất bao lâu* để JVM phối hợp luồng. GC log giải thích collector đang làm gì trong phần thời gian tại safepoint. Thread dump hoặc JFR giúp xác định thread nào đang chạy, block hoặc chậm đến điểm an toàn.

Một quy trình thực tế:

1. Ghi timestamp của latency spike từ application metrics.
2. Đối chiếu `gc-safepoint.log` để tìm safepoint gần thời điểm đó.
3. Tách reaching time khỏi at-safepoint time.
4. Nếu reaching time cao, tìm thread/native transition hoặc tải CPU có thể làm chậm việc đạt safe state.
5. Nếu at-safepoint time cao, xác định VM operation và đối chiếu GC log hoặc thao tác runtime liên quan.
6. Dùng JFR/thread dump có mục tiêu để xem stack và trạng thái thread; nhớ rằng một số công cụ chẩn đoán có thể tự tạo thêm hoạt động runtime.
7. So sánh nhiều lần tái hiện để phân biệt sự kiện đơn lẻ với vấn đề lặp lại.

Không nên dùng một thread dump chụp sau sự kiện để khẳng định thread nào đã trì hoãn safepoint trước đó. Cần thu thập bằng chứng gần thời điểm xảy ra và đối chiếu timestamp.

## 13. Phân biệt safepoint, handshake, monitor và park

| Cơ chế | Phạm vi | Vai trò |
|---|---|---|
| Safepoint | Toàn JVM hoặc các thread cần tham gia vào VM operation | Phối hợp trạng thái luồng để thực hiện thao tác toàn cục an toàn |
| Handshake | Thread mục tiêu hoặc nhóm thread được chọn | Chạy thao tác nội bộ trên thread mà không cần dừng toàn bộ JVM |
| `synchronized` monitor | Các thread cạnh tranh cùng monitor | Bảo vệ vùng critical section của ứng dụng |
| `LockSupport.park()` | Thread gọi park | Tạm dừng thread cho đến khi được unpark hoặc điều kiện liên quan xảy ra |
| `Thread.sleep()` | Thread gọi sleep | Chờ trong khoảng thời gian; không giải phóng monitor đang giữ |

Một thread đang park hoặc chờ monitor có thể được JVM xem là ở trạng thái an toàn cho một số VM operation. Nhưng park/monitor không tự tạo ra một safepoint toàn cục.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Safepoint là một lệnh Java | Đây là cơ chế nội bộ để JVM phối hợp trạng thái các luồng |
| Mọi GC đều dừng toàn bộ ứng dụng trong toàn bộ chu kỳ | Collector có thể có pha concurrent; chỉ một số pha cần safepoint/STW |
| Mọi luồng phải chạy đến cùng một dòng code | Mỗi luồng cần đạt trạng thái an toàn; vị trí cụ thể có thể khác nhau |
| Luồng đang sleep luôn phải thức dậy để đến safepoint | JVM có thể dùng trạng thái blocked/park đã biết là an toàn |
| Safepoint synchronization time chính là thời gian GC | Đây là thời gian đưa luồng đến safe state; operation time là phần công việc sau đó |
| Một safepoint dài luôn do GC chậm | Có thể do reaching time dài, VM operation khác hoặc nhiều yếu tố runtime |
| Handshake dừng mọi luồng giống safepoint | Handshake nhắm đến thread mục tiêu hoặc nhóm được chọn |
| Handshake thay thế hoàn toàn safepoint | Thao tác cần trạng thái toàn cục vẫn có thể cần safepoint |
| Uncommon blocking/native call không liên quan safepoint | Native transition và JNI critical region có thể ảnh hưởng khả năng phối hợp runtime |
| `synchronized` là cơ chế safepoint | Monitor bảo vệ dữ liệu ứng dụng; safepoint là cơ chế phối hợp nội bộ JVM |

## 15. Tự kiểm tra kiến thức

1. Safepoint là gì và JVM cần nó để bảo đảm điều gì?
2. Vì sao một số pha GC cần phối hợp trạng thái của các Java thread?
3. VM thread yêu cầu safepoint và Java thread phản hồi yêu cầu theo cơ chế khái quát nào?
4. Safepoint poll thường xuất hiện ở những vị trí nào trong mã thực thi?
5. Vì sao một Java loop thông thường thường vẫn có thể đạt safepoint?
6. Thread đang block hoặc ở native state được JVM xử lý như thế nào?
7. Phân biệt reaching/synchronization time và at-safepoint time.
8. Thread-local handshake khác global safepoint về phạm vi và mục đích như thế nào?
9. Vì sao handshake không thể thay thế safepoint cho mọi thao tác toàn cục?
10. Cần kết hợp safepoint log, GC log và thread dump ra sao khi p99 latency tăng?

## 16. Ghi nhớ

Safepoint là trạng thái phối hợp để JVM thực hiện những VM operation cần trạng thái nhất quán của các Java thread. VM thread yêu cầu, các thread đi đến poll hoặc trạng thái an toàn, rồi runtime thực hiện operation và giải phóng chúng. Khi phân tích thời gian, hãy tách thời gian reaching safepoint khỏi thời gian operation chạy tại safepoint. Thread-local handshake cho phép JVM phối hợp riêng với một thread mà không dừng toàn bộ JVM, nhưng không thay thế safepoint khi thao tác cần trạng thái toàn cục. Kết hợp unified safepoint log, GC log, JFR và thread dump để xác định nguyên nhân thay vì chỉ nhìn tổng pause time.
