# Verifying Processes, Ports, and Resources After Shutdown

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish stopping a single web application, pausing request acceptance, and stopping an entire Tomcat process.
- Perform shutdown through the appropriate management mechanism on Linux and Windows.
- Identify the exact PID and Tomcat instance when a host runs multiple instances or multiple Java processes.
- Inspect listeners, TCP connections, and port states after shutdown.
- Distinguish lingering sockets in TIME_WAIT from an actively listening process.
- Verify release of file descriptors, handles, threads, connection pools, and external resources.
- Investigate cases where a service reports stopped while processes or ports still persist.

## 2. What Does "Tomcat Has Stopped" Mean?

When verifying a shutdown result, confirm the exact target you asked to stop. Tomcat has multiple lifecycle levels:

| State | What Has Happened | What May Still Be Running |
|---|---|---|
| A Servlet or component destroyed | Component no longer serves requests for its mapping | Web application, Context, Connector, and JVM |
| A Context stopped/reloaded | One web application stopped or reloaded | Other Contexts, Host, Engine, Connectors, and JVM |
| Connector paused | Connector temporarily stops accepting new requests per its mechanism | JVM, Container, sessions, and in-flight connections |
| Tomcat Server stopped | Catalina completed lifecycle stop for Server and its components | JVM process may still be cleaning up or held by threads/hooks |
| JVM process exited | OS terminated the Java process | Off-process state such as logs, written files, persisted sessions, or remote resources |

In production operations, the requirement is usually stopping the entire Tomcat instance. Verify three things together: the exact process exited, ports owned by that instance no longer have a listener from that process, and resources held by the process were released.

A Spring Boot application with embedded Tomcat is different: stopping embedded Tomcat may only stop the web server inside the application while the JVM continues running other components. Therefore, determine whether you are operating standalone or embedded Tomcat before drawing conclusions from a PID.

## 3. How Does Shutdown Happen?

With standalone Tomcat, shutdown requests normally go through one of two mechanisms:

- Sending a shutdown command to the control port of the Server element in server.xml via Catalina scripts or an equivalent admin tool.
- Stopping the process via a service manager or OS process management mechanism. A service wrapper can send a stop signal and wait for Tomcat to exit as configured.

During stop, Catalina executes lifecycle stop across components. Connectors stop accepting new connections; Containers and web applications stop in lifecycle order; Servlets, Filters, and Listeners receive their respective destruction callbacks; application-managed resources must be closed. Then JVM shutdown hooks and remaining JVM components finish before the process exits.

~~~mermaid
flowchart TD
    A[Remove node from load balancer] --> B[Wait for in-flight requests to finish]
    B --> C[Send stop command via service or Catalina]
    C --> D[Connector stops accepting new connections]
    D --> E[Container and Context execute lifecycle stop]
    E --> F[Servlet / Filter / Listener release resources]
    F --> G[JVM completes shutdown hooks]
    G --> H[Java process exits]
    H --> I[Verify PID, listeners, sockets, and resources]
~~~

This is a conceptual flow. Exact ordering depends on version, configuration, and service wrapper. A successful stop command indicates only that the request was accepted or the service manager completed its step; always inspect actual process state.

### 3.1. Pulling the Node from Traffic Before Stopping

Behind a reverse proxy or load balancer, mark the node draining or remove it from the pool before stopping. Then wait for running requests, async tasks, and long-lived connections to complete per system policy.

Do not assume a Tomcat shutdown command automatically guarantees every in-flight request drains within your application's SLA. WebSockets, async requests, long uploads/downloads, or background tasks can have separate lifecycles. Wait durations must align with timeouts across load balancers, proxies, and applications.

### 3.2. Shutdown Port

In sample configurations, the Server element may declare a shutdown port:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <!-- Service and Tomcat components -->
</Server>
~~~

Port 8005 is a common value in sample configs, not a mandatory value for every instance. Read the actual configuration, even when values use placeholders. If port is set to -1, the shutdown port is disabled and cannot be used to request shutdown.

The shutdown port is a server control channel, not an HTTP Connector. Never expose this port to user networks. Restrict bind addresses, firewalls, and permissions per Tomcat version requirements. Do not treat the shutdown string in configuration as the sole security control.

## 4. Stopping the Right Tomcat Instance

A single host can run multiple Tomcat instances or share multiple Java applications. Before stopping, identify:

- Service name or systemd unit managing the instance.
- CATALINA_BASE of the instance.
- PID and command line of the Java process.
- Actual HTTP, HTTPS, AJP, shutdown, and JMX ports.
- Whether the process is standalone Tomcat or a JVM hosting embedded Tomcat.

CATALINA_HOME points to the Tomcat installation; CATALINA_BASE points to the instance's configuration and data. Two instances can share CATALINA_HOME while having distinct CATALINA_BASE, PIDs, logs, and ports. Stopping one instance does not stop the others.

### 4.1. Stopping via systemd on Linux

If Tomcat is managed by systemd, use the exact unit name:

~~~sh
sudo systemctl stop tomcat
sudo systemctl status tomcat --no-pager
sudo systemctl show tomcat -p ActiveState -p SubState -p MainPID
sudo journalctl -u tomcat -n 100 --no-pager
~~~

Replace tomcat with the actual unit name. Expected status is usually inactive/stopped with MainPID equal to 0. Inspect logs from the same timeframe to see whether the service stopped normally, timed out, or was killed by the service manager.

If running standalone via Catalina scripts, ensure the exact CATALINA_HOME and CATALINA_BASE are set:

~~~sh
export CATALINA_HOME=/opt/apache-tomcat
export CATALINA_BASE=/srv/tomcat-shop
"$CATALINA_HOME/bin/catalina.sh" stop -wait 30
~~~

Wait arguments and force options vary across script versions. Only use force options after confirming the exact PID and investigating why normal shutdown failed to finish. For systemd-managed instances, prefer systemctl stop so the service manager tracks lifecycle and deadlines.

### 4.2. Stopping via Windows Service

Service names depend on installation method and instance naming. First locate the exact service:

~~~powershell
Get-Service -Name '*Tomcat*'
~~~

Once the service is confirmed, issue stop and inspect:

~~~powershell
Stop-Service -Name 'Tomcat10'
Get-Service -Name 'Tomcat10'
sc.exe queryex Tomcat10
~~~

Tomcat installed as a Windows Service typically uses Apache Commons Daemon/Procrun or an equivalent wrapper. The example name Tomcat10 may not match your host's service name. If multiple instances exist, verify service name, executable path, and PID before acting.

Never run Stop-Process against all java.exe processes on a machine. Hosts may run multiple independent Java services. If a service hangs stopping, investigate service logs, PID, command line, and stop timeout before considering process termination.

## 5. Verifying the Process Has Exited

A "stop command succeeded" message is not enough to prove the Java process exited. Check PID, command line, and service status.

### 5.1. Linux

Query the PID managed by systemd:

~~~sh
systemctl show tomcat -p MainPID -p ActiveState -p SubState
~~~

Search for Tomcat processes:

~~~sh
pgrep -af 'org.apache.catalina.startup.Bootstrap'
~~~

If you recorded the PID before stopping, inspect that specific PID:

~~~sh
ps -o pid,ppid,user,stat,etime,args -p 24680
~~~

Replace 24680 with the actual PID. If no matching process line exists and the unit's MainPID is 0, that is strong evidence the instance exited. If the PID still exists, verify the command line and start time to be sure it is the same process, since the OS can reuse PIDs after a process exits.

CATALINA_PID can be configured so scripts save the instance PID. A PID file still present after shutdown does not by itself prove the process is running; it may be stale. Cross-check the file's PID against the process table, command line, CATALINA_BASE, and service manager before drawing conclusions or removing the file.

### 5.2. Windows

Query the Windows service PID:

~~~powershell
Get-CimInstance Win32_Service -Filter "Name='Tomcat10'" |
    Select-Object Name, State, ProcessId, PathName
~~~

If you recorded the PID, check process and command line:

~~~powershell
$tomcatPid = 24680
Get-Process -Id $tomcatPid -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process -Filter "ProcessId=$tomcatPid" |
    Select-Object ProcessId, ParentProcessId, ExecutablePath, CommandLine
~~~

If Get-Process returns nothing and the service is Stopped with ProcessId 0, the service process has exited. If the service is Stopped yet the old PID still exists, check whether the PID was reused or belongs to a child/separate Java process.

### 5.3. Identifying the Right Process Among Multiple Java Processes

Do not draw conclusions from generic java.exe or java names. Cross-check command lines, Java executable paths, catalina.base/catalina.home properties, process user, parent process, and service unit. A Java process will not use Bootstrap if Tomcat is embedded inside an application.

## 6. Verifying Ports and Sockets After Shutdown

Tomcat often opens multiple ports. Check the effective port list of the specific instance, not just the default HTTP port.

| Port Type | Common Example | Role |
|---|---:|---|
| HTTP Connector | 8080 | Accepts HTTP requests |
| HTTPS Connector | 8443 | Accepts HTTPS requests |
| AJP Connector | 8009 | AJP connectivity if enabled |
| Shutdown | 8005 | Server control channel if enabled |
| JMX remote | Operator-configured | Remote JVM admin/monitoring if enabled |

These numbers are examples only. Connectors may use port placeholders, custom ports, specific bind addresses, or be disabled. Inspect actual server.xml and JVM configuration before checking.

### 6.1. Linux: Checking Listeners

List TCP listeners and owning processes:

~~~sh
sudo ss -ltnp
sudo lsof -nP -iTCP -sTCP:LISTEN
~~~

Filter by specific ports:

~~~sh
sudo ss -ltnp '( sport = :8080 or sport = :8443 or sport = :8009 )'
sudo fuser -v 8080/tcp
~~~

Once Tomcat has exited, ports owned by that process should no longer be in LISTEN state. If a listener remains on an expected port, identify the owning PID. It could be another Tomcat instance, a reverse proxy, another service, or a leftover process.

### 6.2. Windows: Checking Listeners

Use Get-NetTCPConnection:

~~~powershell
Get-NetTCPConnection -State Listen |
    Where-Object { $_.LocalPort -in 8080, 8443, 8009, 8005 } |
    Select-Object LocalAddress, LocalPort, State, OwningProcess
~~~

If you know the instance PID prior to stop, filter by process:

~~~powershell
$tomcatPid = 24680
Get-NetTCPConnection -State Listen |
    Where-Object { $_.OwningProcess -eq $tomcatPid } |
    Select-Object LocalAddress, LocalPort, State, OwningProcess
~~~

netstat is an alternative:

~~~powershell
netstat -ano -p tcp
~~~

Match the PID column against Get-Process or Win32_Process. Never draw conclusions simply because a port number still appears in output; read the TCP state and owning process.

## 7. Distinguishing LISTEN, ESTABLISHED, and TIME_WAIT

A common diagnostic mistake is seeing a port or connection still appear after shutdown and concluding Tomcat has not stopped.

| TCP State | Meaning | Does It Prove Tomcat Is Still Running? |
|---|---|---|
| LISTEN | Socket awaiting new connections on address/port | Find owning PID; if PID is the Tomcat process, the instance has not closed its listener |
| ESTABLISHED | Active TCP connection between two peers | Identify endpoints and PID; may belong to a proxy or another app |
| CLOSE_WAIT | Remote peer closed, local endpoint still must close socket | May indicate local app has not closed connection, but check PID |
| FIN_WAIT or LAST_ACK | Connection in process of closing | Insufficient to conclude a server is still LISTENing |
| TIME_WAIT | Kernel retains state briefly after close to handle delayed packets and prevent connection confusion | Does not prove Tomcat is still running and is not a listener |

TIME_WAIT normally persists after a process closes a socket. This state is managed by the OS TCP stack and can remain visible briefly. Do not hunt for a running Tomcat PID merely because TIME_WAIT entries appear.

Conversely, if a port remains in LISTEN, find the process owner. If the owning PID differs from the stopped Tomcat PID, another process is using the port. If the listener still belongs to the Tomcat PID, the process has not finished shutting down or the stop command targeted the wrong instance.

~~~mermaid
flowchart TD
    A[Inspect port after stop] --> B{Any LISTEN?}
    B -->|No| C{Tomcat PID still alive?}
    B -->|Yes| D[Identify PID owning listener]
    D --> E{PID matches target Tomcat?}
    E -->|Yes| F[Shutdown incomplete or wrong instance targeted]
    E -->|No| G[Investigate other process holding port]
    C -->|No| H[Check TIME_WAIT and off-process resources]
    C -->|Yes| I[Inspect logs, threads, and cleanup stage]
~~~

## 8. Checking File Descriptors, Handles, and Threads

While a process is still running or shutdown is hung, inspect the resources it holds. Once a process exits completely, the OS automatically reclaims its memory address space, file descriptors, handles, and sockets. Therefore, detailed inspection must typically happen before the process disappears or while it is stalled in shutdown.

### 8.1. Linux

List open files and sockets for a PID:

~~~sh
sudo lsof -p 24680
ls -l /proc/24680/fd
~~~

Count file descriptors:

~~~sh
find /proc/24680/fd -maxdepth 1 -type l | wc -l
~~~

While the process still exists, take a thread dump to find threads keeping the JVM from exiting:

~~~sh
jcmd 24680 Thread.print
~~~

jcmd must be compatible with the target JVM and typically requires the same user or appropriate privileges. Without JDK tools, use a Java-version-matched jstack. Do not run dump commands continuously in a loop; capture a snapshot while shutdown is stalled and inspect waiting, blocked, or background threads.

### 8.2. Windows

While the process is running, inspect handle count and working set:

~~~powershell
$tomcatPid = 24680
Get-Process -Id $tomcatPid |
    Select-Object Id, ProcessName, HandleCount, WorkingSet64, StartTime
~~~

Resource Monitor or Process Explorer can inspect handles, files, threads, and sockets for a PID. Once the process exits, Windows reclaims its handles; to see which handle slowed shutdown, observe before the process exits.

## 9. Application Resources and External Systems

Process exit does not mean every side effect of the application vanished. Distinguish OS resources bound to the process from resources living outside the process.

| Resource | On JVM Exit | Additional Verification |
|---|---|---|
| JVM heap and threads | Process memory space and threads reclaimed by OS | Confirm PID disappeared |
| TCP listeners and local sockets | Process sockets closed when process terminates | Check LISTEN, PID owner, and TCP state |
| File descriptors/handles | Reclaimed by OS | Inspect while process is alive if shutdown hangs |
| JDBC connections | Local socket closes; database detects lost connection per TCP/DB rules | Check DB-side connections/sessions and pool logs |
| Database transactions | May roll back on lost connection depending on DB and transaction state | Check open transactions, locks, and DB logs |
| Log files | File handles close on exit; written data remains on disk | Check final log entries and write permissions |
| Temp/cache files on disk | Do not vanish automatically just because JVM exited | Check temp/work folders per cleanup policy |
| Persisted sessions | May persist per Manager/Store configuration | Check persistence policy and session expiration |
| Off-system jobs | Do not stop automatically if already dispatched to external queues/services | Check queues, schedulers, and job state in owning systems |

### 9.1. Connection Pools and Databases

Applications should close DataSource pools during lifecycle shutdown. If pools are not closed, housekeeping threads or connections may keep the JVM running. If the process was killed, local TCP connections close as the OS reclaims sockets; the database detects connection loss via timeouts or its own checks.

When verification is required, check active connections for the application user/schema in the database, open transactions, and locks. Do not assume the database is clean just because the Tomcat PID vanished; the database is an independent process and may take time to detect dropped connections.

### 9.2. Temp Files, Work, and Logs

Tomcat uses temp and work directories for runtime data, JSP compilation, and temporary files. Certain files may be retained after shutdown for subsequent startups or diagnostics. Never delete entire work/temp directories while another instance shares them or before verifying the exact CATALINA_BASE.

Logs should flush/close during lifecycle shutdown. If logs lack shutdown completion lines, check systemd/service wrapper logs and JVM logs. The final log line is a diagnostic milestone, not sole proof that the process exited.

## 10. When Service Reports Stopped Yet PID or Port Persists

Investigate in the following order:

1. Confirm the service name, unit file, and PID managed by the service manager.
2. Match the PID against command line, user, CATALINA_BASE, and start time.
3. Inspect remaining listeners and the PID owning each listener.
4. If the exact Tomcat PID remains alive, inspect shutdown logs and thread dumps to identify what is waiting.
5. Check long requests, async tasks, WebSockets, application-created executors, JDBC pools, thread-locals, shutdown hooks, and listeners not releasing resources.
6. Check service manager timeouts. systemd may enforce a stop timeout and kill action when expired; Windows service wrappers also have their own timeouts and stop mechanics.
7. Consider forceful termination only after confirming the exact PID, saving needed logs/dumps, and evaluating the impact of cutting off requests or transactions.

A Java process may stay alive without any listeners because it is running shutdown hooks or waiting for non-daemon threads to exit. In that scenario, closed ports do not mean the JVM has exited.

If the old PID is gone yet the port still shows LISTEN, find the new process owner. Another instance may have auto-restarted, another service may have claimed the port, or the PID may have been reused. Never kill a process merely because it holds a port previously used by Tomcat.

## 11. Quick Diagnostic Table

| Observation | Likely Interpretation | Next Step |
|---|---|---|
| Service inactive, MainPID=0, no Tomcat PID, no instance listeners | Process-level shutdown succeeded | Check final logs, DB connections, and external tasks if needed |
| Service inactive yet Java PID still exists | Service wrapper exited while JVM/child kept running, or PID reused | Check command line, parent PID, and service configuration |
| Tomcat PID alive, no listeners | JVM in cleanup phase or held by threads/hooks | Read shutdown logs and take a thread dump |
| PID gone, port still LISTEN | Another process holds the port or instance auto-restarted | Identify PID owning the listener |
| Only TIME_WAIT remains | TCP stack holding closed connection state | Do not treat as evidence Tomcat is still running |
| Database still shows connections briefly | DB has not detected peer close yet or connections belong elsewhere | Check client address, DB user, session age, and timeouts |
| PID file exists yet process does not | Stale PID file | Verify service and PID reuse before cleaning file |
| Process gone yet temp/work contain files | Runtime files kept by design or cleanup skipped | Check CATALINA_BASE and cleanup policy; do not delete arbitrarily |

## 12. Practical Example: Stopping a Tomcat Node on Linux

Suppose an instance uses systemd unit tomcat-shop, CATALINA_BASE is /srv/tomcat-shop, and Connectors use ports 8080 and 8443.

Before stopping, identify PID and ports:

~~~sh
sudo systemctl show tomcat-shop -p MainPID -p ActiveState
pgrep -af 'org.apache.catalina.startup.Bootstrap'
sudo ss -ltnp
~~~

Remove the node from the load balancer, wait for running requests per drain policy, then stop:

~~~sh
sudo systemctl stop tomcat-shop
sudo systemctl status tomcat-shop --no-pager
sudo systemctl show tomcat-shop -p MainPID -p ActiveState -p SubState
~~~

Check listeners:

~~~sh
sudo ss -ltnp '( sport = :8080 or sport = :8443 )'
~~~

If the unit is inactive, MainPID is 0, the Tomcat PID disappeared, and no instance listeners remain on those two ports, you can confirm process shutdown completed. If TIME_WAIT entries appear, those are post-close TCP states; verify PID ownership rather than concluding Tomcat is still running.

If the PID persists, collect logs:

~~~sh
sudo journalctl -u tomcat-shop -n 200 --no-pager
~~~

If the process stays alive and JDK tools are available, take a thread dump:

~~~sh
sudo -u tomcat jcmd 24680 Thread.print
~~~

Substitute actual user and PID. From the thread dump, locate threads waiting on executors, connection pools, async tasks, or shutdown hooks. Once the cause is understood, fix application lifecycles or timeouts in the next release.

## 13. Post-Shutdown Checklist

- Removed node from load balancer and waited for active requests per system policy.
- Stopped the right service or right CATALINA_BASE.
- Service manager reports stopped/inactive status.
- MainPID is 0 or target Tomcat PID no longer exists.
- Target Tomcat process no longer holds HTTP, HTTPS, AJP, shutdown, or JMX listeners.
- For any remaining TCP entries, distinguished LISTEN/ESTABLISHED/CLOSE_WAIT from TIME_WAIT.
- If shutdown stalled, inspected logs and collected thread dumps before forceful termination.
- Checked JDBC pools, transactions, and database connections when required by operations.
- Final logs flushed; process file handles and sockets closed upon process exit.
- Stale PID files, temp/work files, and session persistence handled per instance policy.
- No unrelated Java processes stopped accidentally during verification.
- Retained evidence of stop timestamp, PID, service state, and listener checks for audit/incident review.

## 14. Conclusion

Verifying Tomcat shutdown requires checking at the service, process, and socket layers. A service reporting stopped is only one signal; confirming the PID exited and no listeners owned by that instance remain is what proves the standalone Tomcat process terminated. TCP states like TIME_WAIT can persist after the process closes sockets and do not mean Tomcat is still running.

When confirming resources have been released, distinguish process-scoped resources from resources in external systems. JVM exit frees process heap, threads, file descriptors, and local sockets; database sessions, transactions, files on disk, persisted sessions, or jobs already dispatched externally must be verified through each owning system's mechanisms.
