# From Power-On to Firmware: POST, BIOS, and UEFI

When the power button is pressed, a computer cannot immediately run the operating system. First, the power supply and motherboard must bring the hardware to a stable state; the CPU begins executing initialization code; the firmware checks and configures essential devices; and finally the firmware locates a boot program to transfer control to the operating system's bootloader.

This sequence of operations is commonly referred to collectively as the **boot process**. On personal computers, firmware typically belongs to one of two interface generations: legacy BIOS or modern UEFI. POST is the set of hardware checks during the initialization phase, which may take place across multiple firmware steps. Understanding these parts helps explain why a machine may turn on its lights without completing POST, pass POST but fail to find an operating system, or display error messages before the operating system appears.

## 1. Where does firmware reside and what does it do?

**Firmware** is low-level software stored in non-volatile memory, typically a flash chip on the motherboard or inside a device. When the machine is powered on, firmware is among the very first code that the CPU executes. It provides hardware initialization steps and an environment to select and load a boot program.

On modern personal computers, system firmware is usually stored in an SPI flash chip. Users can update firmware using tools provided by the manufacturer. Firmware may contain code for multiple platform components such as the CPU, chipset, memory controller, and device interfaces. The specific organization depends on the motherboard manufacturer and hardware platform.

Firmware is not the operating system. At the time firmware begins running, the kernel and operating system services have not yet been loaded. Firmware performs the tasks required so the machine can locate and hand off control to the next boot program.

## 2. From the power button to the CPU's first instruction

On a desktop computer using an ATX power supply, the startup sequence can be described as follows:

1. **Receiving the power-on request:** when the user presses the power button, control circuitry on the motherboard receives the signal and requests the power supply to turn on the main power rails. The power button typically does not supply power directly to the CPU.
2. **Stabilizing the power rails:** the power supply delivers the required voltage levels to the motherboard. Power delivery circuitry on the board then generates the appropriate voltage levels for the CPU, RAM, and other components.
3. **Signaling power stability:** once the power rails reach operating conditions, the power supply may assert the `PWR_OK` (Power Good) signal. Platform control circuitry coordinates power signals, clock signals, and reset signals to allow the CPU to begin operating.
4. **The CPU leaves reset:** the CPU begins fetching instructions at the startup address defined by the architecture. On x86-based PCs, the CPU starts at the reset vector in the physical address region near the top of the 32-bit address space; firmware is mapped so that initial code can execute from this location.
5. **Running initial firmware code:** the CPU executes the platform initialization code. Firmware establishes the minimum conditions needed to continue configuring the CPU, chipset, memory, and devices.

This is a general model. Laptops, servers, embedded systems, and other CPU architectures may use different power controllers, reset sequences, and startup addresses. The x86 reset vector example does not apply to all types of computers.

```mermaid
flowchart TD
    A[Press power button] --> B[Motherboard requests power supply to turn on]
    B --> C[Power rails stabilize]
    C --> D[Power-good signal and reset conditions met]
    D --> E[CPU leaves reset and fetches instruction at reset vector]
    E --> F[Execute firmware code]
    F --> G[Platform initialization and hardware checks]
    G --> H[Select boot device]
    H --> I[Load bootloader or boot application]
    I --> J[Transfer control to the operating system]
```

## 3. POST: hardware checks at startup

**POST (Power-On Self-Test)** is the set of checks that firmware performs at startup to determine whether essential components are working well enough to proceed. POST is not a single test with a fixed checklist for every machine. The specific tests and when they run depend on the platform, manufacturer, and firmware configuration; some initialization and testing steps may be interleaved.

Components commonly checked or initialized include:

- **CPU and platform:** checking initialization conditions for the processor, chipset, and required platform functions.
- **RAM memory:** detecting memory modules, reading configuration information from SPD, setting parameters, and performing memory training. Firmware may run several memory tests, though a standard POST does not mean all of RAM has been tested against every fault pattern.
- **Graphics and display devices:** initializing the graphics adapter or display device so firmware can output messages to the screen.
- **Devices and controllers:** detecting storage controllers, keyboards, connection ports, and devices needed for the boot process.
- **Platform configuration:** applying firmware settings, configuring clocks, and enabling hardware features according to system policy.

If a critical component fails to initialize, firmware may halt the process, display an error code, or emit diagnostic signals. If the required steps succeed, firmware proceeds to the stage of locating a boot device.

### POST signals and how to read errors

Depending on the motherboard, diagnostic information may appear in the form of:

- **On-screen messages:** such as memory, CPU, or boot-device-not-found errors.
- **Diagnostic LEDs:** some boards have CPU, DRAM, VGA, and BOOT LEDs. An LED remaining lit at one position can suggest which step encountered an error.
- **POST codes:** some motherboards or servers display hex codes to indicate the testing or initialization step.
- **Beep codes:** the system speaker emits a sequence of beeps according to the conventions of the firmware or computer manufacturer.

There is no single beep-code or POST-code table shared across all vendors. You must consult the documentation for the exact computer model or motherboard. The absence of beeps is also not enough to conclude that POST succeeded, because many machines lack a system speaker or use other diagnostic methods.

## 4. How does legacy BIOS boot a machine?

**BIOS (Basic Input/Output System)** is firmware following the traditional PC model. BIOS provides basic services to initialize hardware and support boot programs. In the common legacy boot path, BIOS performs POST, selects a device according to the boot order, reads the initial boot area from the device, and transfers control to that boot code.

For a drive using the MBR (Master Boot Record) partitioning scheme, the typical path is:

1. BIOS selects a drive according to the configured boot order.
2. BIOS reads the first boot sector of the drive, typically the MBR, into a standard memory region (usually at physical address `0x7C00` on IBM PC-compatible PCs).
3. BIOS transfers control to the boot code in that sector.
4. The MBR code locates the appropriate partition or loads the next stage of the bootloader.
5. The bootloader proceeds to load the kernel and required operating system components.

Traditional MBR has a small amount of space for boot code and the partition table. Therefore, the bootloader typically requires multiple stages: code in the MBR loads larger code located elsewhere, and that code then finds and loads the kernel. The specific implementation depends on the operating system and bootloader.

Legacy BIOS typically provides services via software interrupts, for example the disk access service `INT 13h`. The bootloader can use these services in its early stage before setting up its own device access mechanisms. Traditional BIOS operates in the 16-bit PC boot environment; this is a major difference compared to UEFI's EFI application model.

## 5. UEFI: modern firmware and Boot Manager

**UEFI (Unified Extensible Firmware Interface)** is an interface specification between platform firmware and boot software. On modern computers, users often still call the firmware "BIOS" out of habit, but most new systems actually use UEFI firmware. UEFI is not merely a graphical setup screen; it defines how firmware provides services, manages devices, and loads EFI programs.

One common way to describe UEFI/PI firmware architecture divides the process into the following phases. Phase names help explain the workflow; implementation details and the extent to which each phase is present depend on the platform.

| Phase | Primary Role |
| --- | --- |
| SEC (Security) | Very early entry point after reset; sets up a minimal environment and hands off to the initialization phase before DRAM is ready. |
| PEI (Pre-EFI Initialization) | Initializes essential hardware, especially memory, to create a more stable execution environment. |
| DXE (Driver Execution Environment) | Loads UEFI drivers and services, discovering and configuring many platform devices. |
| BDS (Boot Device Selection) | Applies boot policy, selects a boot entry, and transitions to the chosen boot program. |
| TSL (Transient System Load) | Stage where a boot program or OS loader uses UEFI boot services. |
| RT (Runtime) | UEFI services retained so the OS can invoke them after exiting the boot environment, if supported by the platform and OS. |

During UEFI boot, the **Boot Manager** reads boot variables stored in the firmware's non-volatile variable storage. Common variables include:

- `BootOrder`: the priority order of boot entries.
- `Boot####`: describes a boot entry, typically containing a device path and a path to an EFI application.
- `BootNext`: requests trying a specific boot entry on the next boot.

Firmware can locate the boot application on the drive's **EFI System Partition (ESP)**. The ESP is typically formatted as FAT and contains EFI executables, such as the operating system's bootloader. Firmware loads an EFI application matching the platform architecture and transfers control to it. UEFI can also support booting from the network or other devices if the firmware has the corresponding drivers and configuration.

Once the bootloader has loaded the kernel and prepared the operating system environment, it calls the `ExitBootServices` service to end the phase of using UEFI boot services and hand over management of most platform resources to the operating system. Some UEFI runtime services may continue to be used afterward, such as time services or firmware variables, depending on the operating system and platform.

## 6. Comparing legacy BIOS and UEFI

| Aspect | Legacy BIOS | UEFI |
| --- | --- | --- |
| Boot model | Firmware selects a device and transfers control to boot code in a sector | Firmware Boot Manager selects and loads an EFI application |
| Software interface | Traditional BIOS services, often via interrupts such as `INT 13h` | Protocols, drivers, and services defined by UEFI |
| Initial environment on PC | 16-bit legacy PC model | EFI execution environment matching firmware architecture, typically 32-bit or 64-bit on modern PCs |
| Common partitioning | MBR | GPT with an EFI System Partition |
| Boot entries | Typically relies on device order | Has boot entries stored in firmware variables such as `BootOrder` and `Boot####` |
| Extensibility | Limited to the traditional BIOS model | Supports EFI drivers and applications, handling many types of boot devices |
| Boot protection | No standard UEFI Secure Boot | Can support Secure Boot to verify boot component signatures against a trust policy |

MBR commonly goes with legacy BIOS and GPT commonly goes with UEFI, though this is a prevalent pairing rather than an absolute rule for every firmware and operating system. Some UEFI firmware includes a Compatibility Support Module (CSM) to run the legacy boot path. CSM helps compatibility with older software, but it may prevent using certain UEFI features such as Secure Boot in that configuration.

### What does Secure Boot protect?

**Secure Boot** is a UEFI mechanism that uses key and signature policies to verify EFI applications before allowing them to run. Firmware can trust bootloaders signed by an accepted key while rejecting components whose signatures are revoked or do not satisfy policy.

Secure Boot helps reduce the risk of malware replacing the bootloader before the operating system starts. However, it does not encrypt data on the drive, does not replace firmware updates, and does not by itself protect every component in the system. Secure Boot also differs from **Measured Boot**: Secure Boot enforces an allow-or-deny policy, whereas Measured Boot records measurements of boot components so another trusted component, such as a TPM, can verify system state later.

## 7. Firmware settings, NVRAM, and the CMOS battery

Users can open the firmware configuration screen to change boot order, enable/disable Secure Boot, configure devices, enable hardware virtualization, or adjust certain performance parameters. On UEFI machines, this screen is still frequently called "BIOS Setup" by manufacturers.

Settings can be stored in firmware variables in non-volatile memory (NVRAM or an equivalent storage area). On traditional PCs, part of the BIOS settings was typically tied to CMOS RAM and maintained by an RTC/CMOS battery. On modern systems, the battery mainly maintains the real-time clock; many UEFI settings are stored in flash or dedicated non-volatile storage. Therefore, removing the battery does not necessarily erase all settings on every motherboard.

If the date and time continually reset or firmware reports lost configuration after unplugging power, a weak RTC battery may be one cause. If boot order changes are not retained, you need to examine the battery, the firmware variable storage mechanism, and the device's management policies.

## 8. Reading symptoms to identify the failing stage

Where the machine stops often helps narrow down the problem. The table below only provides initial troubleshooting directions; a single symptom can have multiple causes.

| Symptom | Possibly related stage | Troubleshooting direction |
| --- | --- | --- |
| No lights, fans, or signs of power | Power supply and power control circuitry | Check wall outlet, power cord, PSU switch, motherboard power connectors, and CPU power. |
| Fans spin but DRAM or CPU LED indicates error | Platform initialization or POST | Check RAM/CPU seating, power connectors, compatibility configuration, and diagnostic codes in the board manual. |
| POST completes but reports no boot device found | Boot Manager or storage device | Check whether the drive is detected, boot order, UEFI boot entries, ESP, and bootloader. |
| Firmware menu works but OS fails to run | Bootloader or kernel loading stage | Check boot entry, bootloader files, Secure Boot settings, and OS health. |
| Date/time or some settings lost after power disconnect | RTC or firmware configuration storage | Check the RTC battery and the settings storage mechanism for that exact model. |

When troubleshooting POST failures, start with a minimal configuration and change one factor at a time: disconnect power before removing or installing components, check all connectors, test RAM configurations according to the motherboard manual, and record LED or POST codes. Do not extrapolate from generic error codes on the Internet because the same code can have different meanings across manufacturers.

## 9. How does a complete boot proceed?

Imagine a UEFI computer with an SSD containing an operating system:

1. The user presses the power button. The motherboard requests the power supply to deliver power; power rails stabilize and the CPU is released from reset.
2. The CPU begins executing firmware from the reset vector. Firmware initializes the CPU, memory controller, and RAM, then continues configuring platform devices.
3. POST steps and device initialization complete sufficiently for firmware to continue. Firmware detects the storage controller and the SSD.
4. The UEFI Boot Manager reads `BootOrder`, selects the operating system's boot entry, and locates the corresponding bootloader file on the ESP.
5. Firmware loads the EFI application. The bootloader reads its boot configuration, loads the kernel along with required components, and calls `ExitBootServices` when ready to hand off control.
6. The kernel takes over the CPU, memory, and devices according to the operating system architecture; system services and processes begin running.

Importantly, the stages have distinct responsibilities. POST answers whether hardware initialized well enough to proceed; the Boot Manager answers which boot program will be run; the bootloader and kernel are responsible for bringing the operating system into operation.

## 10. Key takeaways

- Firmware is low-level software stored in non-volatile memory that runs before the operating system.
- The sequence of power-on, voltage stabilization, reset, and CPU startup is platform-dependent; for example, the x86 reset vector applies only to x86 systems.
- POST is the set of hardware checks and initializations during firmware startup. Its contents and diagnostic codes vary by manufacturer.
- Legacy BIOS typically transfers control to boot code in a device sector; UEFI Boot Manager loads an EFI application from a supported device or boot source.
- UEFI commonly pairs with GPT and an EFI System Partition, and can also provide Secure Boot to verify boot components against a trust policy.
- Firmware only prepares the platform and loads a boot program. The bootloader then loads the kernel, after which the operating system takes over the system.
